---
title: Go templates and profile snippets
description: Build two Xray profiles from one Go template, set variables and share routing rules across profiles.
---

Suppose two nodes use the same Xray configuration except for the inbound tag and port. In **Config Profiles**, you can save one Go template and give each profile its own set of variables. We'll also put a shared routing rule in a snippet that works in plain JSON profiles too.

To change the configuration clients receive through a subscription link, see [subscription templates](../templates/).

## Create the first profile

Open **Variables** and create a set named `DE`. You choose the field names. For this example, use the following JSON object.

```json
{
  "tag": "DE-01",
  "port": 443,
  "sniffing": true,
  "destOverride": ["http", "tls"]
}
```

Click **Check and preview**, then **Apply changes**. Under **Templates**, save the following Go template as `SS` using the same steps. Until you link a profile, the panel can only check the template syntax.

```json
{
  "inbounds": [
    {
      "tag": {{ json .Vars.tag }},
      "port": {{ .Vars.port }},
      "protocol": "shadowsocks",
      "settings": {
        "clients": [],
        "method": "chacha20-ietf-poly1305",
        "network": "tcp,udp"
      },
      "sniffing": {
        "enabled": {{ .Vars.sniffing }},
        "destOverride": {{ json .Vars.destOverride }}
      }
    }
  ],
  "outbounds": [
    { "tag": "DIRECT", "protocol": "freedom" },
    { "tag": "BLOCK", "protocol": "blackhole" }
  ],
  "routing": { "rules": [] }
}
```

1. Start creating a profile, enter a name and click **Use a Go template**.
2. Select the `SS` template and the `DE` variable set. Click **Check and preview**.
3. Open **Expanded JSON**. Look for `"tag": "DE-01"` and `"port": 443` in the inbound. Click **Apply changes** if the values look right.

For the second profile, create an `NL` set with the same fields. Change the tag to `NL-01` and the port to `8443`, then use the same `SS` template. Each inbound tag must be unique across all profiles and contain 1 to 64 characters.

## Use variables

Gowave runs the Go template and parses the output as a single JSON object. Access the fields of your variable set through `.Vars`. If you omit the set, `.Vars` is an empty object.

| Type | Expression | Output for DE |
| --- | --- | --- |
| String | `{{ json .Vars.tag }}` | `"DE-01"` |
| Number | `{{ .Vars.port }}` | `443` |
| Boolean | `{{ .Vars.sniffing }}` | `true` |
| Array | `{{ json .Vars.destOverride }}` | `["http","tls"]` |

The `json` function quotes strings and escapes special characters. You can also pass an entire object. For example, if the set contains `"log": {"loglevel": "warning"}`, insert it with `"log": {{ json .Vars.log }}`.

To omit the protocol list when sniffing is off, replace the `sniffing` object in the template with this conditional block.

```json
"sniffing": {
  "enabled": {{ .Vars.sniffing }}
  {{ if .Vars.sniffing }}, "destOverride": {{ json .Vars.destOverride }}{{ end }}
}
```

The comma is inside the condition. When the value is `false`, only `"enabled": false` remains. If the template reads a missing field, the preview fails. Check the spelling and case of the field name in both the template and the variable set.

## Snippets

Open **Snippets** and click **Create snippet**. Enter a name and a nonempty JSON array of objects. Keep the square brackets even for a single rule. Gowave substitutes template variables before it expands snippet references. Go expressions inside snippets are never evaluated.

### Insert rules into a list

Save the following rule as `blockPrivate`. It sends traffic destined for private IP addresses to the `BLOCK` outbound in our template.

```json
[
  { "ip": ["geoip:private"], "outboundTag": "BLOCK" }
]
```

In `SS`, replace the empty `routing.rules` array with this one.

```json
[
  { "snippet": "blockPrivate" },
  { "network": "tcp,udp", "outboundTag": "DIRECT" }
]
```

In **Expanded JSON**, the `BLOCK` rule should come before the catch-all `DIRECT` rule. Each object in the snippet becomes a separate list item. References in `outbounds` and `routing.balancers` work the same way.

### Share top-level settings

Create a snippet named `commonLog` with the following content.

```json
[
  { "log": { "loglevel": "warning" } }
]
```

Insert `"snippets": ["commonLog"],` just after the opening brace of the template. The expanded JSON now includes a `log` section. If the profile already defines `log`, Gowave keeps that entire section without merging nested fields.

If multiple snippets define the same section, the last one in the list wins. The top-level `snippets` list cannot supply `api`, `inbounds`, `metrics`, `snippets` or `stats`.

## Update profiles and nodes

Editing a template or variable set affects all linked profiles. Review **Changes** and the node list before applying. Changing an inbound tag prompts you to remove the old inbound and its links. Check which hosts and squads will lose those links before confirming.

After applying, wait for the results on active nodes. **Saved in the panel** only confirms that the panel stored your changes.

If you edited a snippet, save it and select **View computed** in the profile menu to inspect the result. Then select **Sync** in the snippet menu. Gowave queues updates for nodes using the snippet and skips disabled nodes.

To edit JSON manually again, choose **Change or detach template**, then **Detach template**. Preview and apply the change. The profile keeps its current JSON, including snippet references.
