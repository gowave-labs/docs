#!/usr/bin/env -S uv run --script
# /// script
# dependencies = ["pyyaml==6.0.5"]
# ///
"""Generate public/api/openapi.json and openapi.yaml from a Gowave checkout.

Gowave endpoints outside the contract come from scripts/openapi-gowave.json.
Gowave changes to contract endpoints are patched in below.

Usage: uv run scripts/sync_openapi.py [--check | --review] [path/to/gowave]
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repo", nargs="?", type=Path, default=Path.home() / "gowave")
mode = parser.add_mutually_exclusive_group()
mode.add_argument(
    "--check",
    action="store_true",
    help="Check both downloads and backend changes without writing files",
)
mode.add_argument(
    "--review",
    action="store_true",
    help="Record a reviewed backend after checking both downloads",
)
args = parser.parse_args()
here = Path(__file__).resolve().parent
repo = args.repo.resolve()
backend = repo / "backend" if (repo / "backend").is_dir() else repo / "backend-go"
source = backend / "internal/contracts/openapi.json"
overlay_path = here / "openapi-gowave.json"
target = here.parent / "public/api"
review = here / "backend-review.json"

spec = json.loads(source.read_text(encoding="utf-8"))
overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
contract = spec.get("info", {}).get("version", "")
spec["info"]["title"] = "Gowave API"
spec["info"]["description"] = (
    f"Gowave implements the Remnawave backend API, contract `@remnawave/backend-contract` {contract}. "
    "Send requests to your panel at `https://<panel domain>/api/...`. "
    "Endpoints Gowave adds on top of the contract are under **Gowave extensions**."
)

# The upstream export marks even login as bearer-protected. Match the public
# routes in server.go and the protected prefixes in contracts.AdminOnly.
for path, ops in spec["paths"].items():
    if path.startswith("/api/auth/") or path in (
        "/api/system/health",
        "/api/sub/{shortUuid}/info",
    ):
        for op in ops.values():
            op["security"] = []
    elif path.split("/")[2] in {"tokens", "passkeys", "remnawave-settings", "node-ssh"}:
        for op in ops.values():
            op["security"] = [{"adminBearerAuth": []}]

# Extensions must not shadow the contract: if upstream adds the same route,
# drop it from the overlay instead of silently replacing it.
for path, ops in overlay["paths"].items():
    for method, op in ops.items():
        if method in spec["paths"].get(path, {}):
            sys.exit(
                f"{method.upper()} {path} is in the contract now, remove it from {overlay_path}"
            )
        spec["paths"].setdefault(path, {})[method] = op
spec.setdefault("components", {}).setdefault("schemas", {}).update(
    overlay.get("schemas", {})
)
schemes = spec["components"]["securitySchemes"]
schemes["bearerAuth"]["description"] = (
    "Panel API token with the required permissions or an administrator session JWT."
)
schemes.update(overlay["securitySchemes"])
for ops in spec["paths"].values():
    for op in ops.values():
        if op["security"] == [{"adminBearerAuth": []}]:
            op["responses"].setdefault(
                "403", {"description": schemes["adminBearerAuth"]["description"]}
            )
spec["tags"] = overlay.get("tags", []) + [
    t
    for t in spec.get("tags", [])
    if t["name"] not in {o["name"] for o in overlay.get("tags", [])}
]


def json_body(op):
    return op["requestBody"]["content"]["application/json"]["schema"]


def response_body(op):
    return op["responses"]["default"]["content"]["application/json"]["schema"][
        "properties"
    ]["response"]


# UpdateNodeCommand: Gowave accepts how the traffic counter starts.
json_body(spec["paths"]["/api/nodes"]["patch"])["properties"][
    "trafficTrackingStart"
] = {
    "type": "string",
    "enum": ["keep", "zero", "period"],
    "description": (
        "Gowave extension. Applies when this update turns `isTrafficTrackingActive` on: "
        "`keep` keeps the bytes counted since the last reset (the default, as upstream), "
        "`zero` starts from nothing, `period` counts the current period from the usage history."
    ),
}

# Yandex sign-in is removed; the fields stay for contract compatibility.
YANDEX = "Not supported by Gowave: Yandex sign-in is removed. The provider is always disabled and saved settings are discarded."
for path in ("/api/auth/oauth2/authorize", "/api/auth/oauth2/callback"):
    json_body(spec["paths"][path]["post"])["properties"]["provider"]["description"] = (
        "`yandex` is not supported by Gowave."
    )
settings = spec["paths"]["/api/remnawave-settings"]
for schema in (
    json_body(settings["patch"])["properties"]["oauth2Settings"],
    response_body(settings["get"])["properties"]["oauth2Settings"]["anyOf"][0],
    response_body(settings["patch"])["properties"]["oauth2Settings"]["anyOf"][0],
):
    schema["properties"]["yandex"]["description"] = YANDEX

# Response rule headers: Gowave stores and returns an object; the upstream
# key/value array is still accepted in requests and converted.
HEADERS_OBJECT = {
    "type": "object",
    "additionalProperties": {"type": "string", "minLength": 1},
    "description": (
        'Gowave extension: header names mapped to values, for example `{"providerid": "12345"}`. '
        "Names are case-insensitive; a repeated name keeps the last value."
    ),
}


def patch_rule_headers(node, in_request):
    if isinstance(node, dict):
        for key, value in node.items():
            if (
                key == "responseModifications"
                and isinstance(value, dict)
                and "headers" in value.get("properties", {})
            ):
                legacy = value["properties"]["headers"]
                if in_request:
                    legacy = dict(
                        legacy,
                        description="Upstream array format, accepted for compatibility and converted to an object.",
                    )
                    value["properties"]["headers"] = {"anyOf": [HEADERS_OBJECT, legacy]}
                else:
                    value["properties"]["headers"] = HEADERS_OBJECT
            else:
                patch_rule_headers(value, in_request or key == "requestBody")
    elif isinstance(node, list):
        for item in node:
            patch_rule_headers(item, in_request)


for path in ("/api/subscription-settings", "/api/system/testers/srr-matcher"):
    patch_rule_headers(spec["paths"][path], False)

json_text = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
# Expand repeated schema objects instead of emitting YAML anchors and aliases.
yaml_text = yaml.safe_dump(
    json.loads(json_text), allow_unicode=True, sort_keys=False, width=100
)


def route(method, path):
    # Chi and the contract sometimes name the same parameter differently.
    shape = re.sub(r"\{[^}]+\}|:[^/]+", "{}", path.rstrip("/"))
    return f"{method.upper()} {shape}"


def backend_snapshot():
    routes, env, cli = set(), set(), set()
    public = set()
    for file in backend.rglob("*.go"):
        if (
            file.name.endswith("_test.go")
            or "testdb" in file.parts
            or "vendor" in file.parts
        ):
            continue
        code = re.sub(r"(?m)^\s*//.*$", "", file.read_text(encoding="utf-8"))
        for router, method, path in re.findall(
            r'(\w+)\.(Get|Post|Put|Patch|Delete|Head|Options|Trace)\(\s*"(/api/[^"]+)"',
            code,
        ):
            endpoint = route(method, path)
            routes.add(endpoint)
            # The SSH socket validates the ticket and session inside its handler.
            if (
                file == backend / "internal/server/server.go"
                and router in {"public", "r"}
                and path != "/api/node-ssh/ws"
            ):
                public.add(endpoint)
        # RegisterTemplates shares handlers between two prefixes. The catalog
        # inside the variables branch belongs only to that prefix.
        if file == backend / "internal/configprofiles/templates.go":
            prefixes = []
            for line in code.splitlines():
                if assignment := re.search(r'path :?= "(/api/[^"]+)"', line):
                    prefixes.append(assignment[1])
                if call := re.search(r'r\.(\w+)\(path(?:\s*\+\s*"([^"]+)")?,', line):
                    method, suffix = call.groups()
                    for prefix in prefixes[-1:] if "h.catalog" in line else prefixes:
                        routes.add(route(method, prefix + (suffix or "")))
        for call in re.findall(
            r"\b(?:os\.Getenv|os\.LookupEnv|envBool|envList|telegramTarget)\(([^)]*)\)",
            code,
        ):
            env.update(re.findall(r'"([A-Z][A-Z0-9_]+)"', call))
        if file.parent.name in {"server", "cli"} or file.name == "main.go":
            # Only inspect CLI dispatch, not flags passed to Docker and systemctl.
            cli.update(re.findall(r'\bflag\.\w+\(\s*"([\w-]+)"', code))
            cli.update(
                re.findall(
                    r'(?:firstArg|args\[\d+\]|arg|lower)\s*==\s*"([\w-]+)"', code
                )
            )
            for case in re.findall(r'(?m)^\s*case ("[^:\n]+")\s*:', code):
                if file.name in {
                    "server.go",
                    "rescue.go",
                    "main.go",
                } or case.startswith('"-'):
                    cli.update(re.findall(r'"(-{1,2}[\w-]+|[a-z][\w-]*)"', case))

    documented = {route(m, p) for p, ops in spec["paths"].items() for m in ops}
    if missing := documented - routes:
        sys.exit("OpenAPI routes missing in Gowave:\n" + "\n".join(sorted(missing)))
    anonymous = {
        route(m, p)
        for p, ops in spec["paths"].items()
        for m, op in ops.items()
        if not op["security"]
    }
    if mismatch := (public & documented) ^ anonymous:
        sys.exit("Check public route authentication:\n" + "\n".join(sorted(mismatch)))

    def digest(file):
        return hashlib.sha256(file.read_bytes()).hexdigest()

    return {
        "environment": sorted(env),
        "cli": sorted(cli),
        "outsideOpenAPI": sorted(routes - documented),
        "access": {
            name: digest(backend / "internal" / name)
            for name in (
                "contracts/scopes.json",
                "contracts/registry.go",
                "middleware/auth.go",
            )
        },
        "installers": {
            name: digest(repo / name) if (repo / name).is_file() else None
            for name in (
                "install.sh",
                "install-extended.sh",
                "scripts/migrate-node.sh",
                "backend/internal/serviceunit/install.sh",
            )
        },
    }


def check_backend():
    current = backend_snapshot()
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    if args.review:
        review.write_text(
            json.dumps({"base": revision, **current}, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Recorded reviewed backend in {review}")
        return

    previous = json.loads(review.read_text(encoding="utf-8"))
    errors = []
    for name in ("environment", "cli", "outsideOpenAPI"):
        old, new = set(previous[name]), set(current[name])
        errors.extend(f"{name} added: {item}" for item in sorted(new - old))
        errors.extend(f"{name} removed: {item}" for item in sorted(old - new))
    for name, digest in current["access"].items():
        if digest != previous["access"].get(name):
            errors.append(f"Review API permissions in {name}")
    for name, digest in current["installers"].items():
        if digest != previous["installers"].get(name):
            print(f"::warning::Review installation docs for changes to {name}")
    print(
        f"Backend comparison: https://github.com/gowave-labs/gowave/compare/{previous['base']}...{revision}"
    )
    if errors:
        sys.exit(
            "\n".join(errors)
            + "\nReview the changes and run --review after updating the docs."
        )


downloads = {"openapi.json": json_text, "openapi.yaml": yaml_text}
if args.check or args.review:
    stale = [
        name
        for name, text in downloads.items()
        if not (target / name).is_file()
        or (target / name).read_bytes() != text.encode()
    ]
    if stale:
        sys.exit(
            f"Outdated downloads: {', '.join(stale)}. Run uv run scripts/sync_openapi.py {repo}"
        )
    check_backend()
else:
    for name, text in downloads.items():
        (target / name).write_text(text, encoding="utf-8")
print(
    f"OpenAPI JSON and YAML OK (contract {contract}, "
    f"{sum(len(ops) for ops in spec['paths'].values())} operations)"
)
