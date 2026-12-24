"""从 Stash 覆写提取两端共用的路由数据。"""
from pathlib import Path
import re
from urllib.parse import urlsplit

import yaml


def convert(data):
    stash = yaml.safe_load(data)
    groups = stash["proxy-groups"]
    providers = stash["rule-providers"]
    rules = stash["rules"]
    names = {g["name"] for g in groups}
    if len(names) != len(groups) or rules[-1] != "MATCH,未匹配流量":
        raise ValueError("Invalid groups or default rule")
    for group in groups:
        if group["type"] not in ("select", "url-test", "fallback") or set(group) - {
            "name", "type", "include-all", "filter", "interval", "tolerance", "lazy", "proxies", "icon"
        }:
            raise ValueError("Unsupported group")
        if set(group.get("proxies", [])) - names - {"DIRECT"}:
            raise ValueError("Unknown group reference")
        if group["type"] in ("url-test", "fallback"):
            group["url"] = "https://www.gstatic.com/generate_204"
        group.pop("icon", None)
    for name, provider in providers.items():
        url = urlsplit(provider["url"])
        if (not re.fullmatch(r"[A-Za-z0-9-]+", name) or url.scheme != "https"
                or url.netloc not in ("raw.githubusercontent.com", "cdn.jsdelivr.net")
                or set(provider) != {"behavior", "format", "url", "interval"}):
            raise ValueError("Unsupported rule provider")
        provider.update(type="http", path=f"./shared-rules/{name}.yaml")
    for rule in rules[:-1]:
        kind, value, target, *options = rule.split(",")
        if (kind not in {"DOMAIN", "DOMAIN-SUFFIX", "IP-CIDR", "IP-CIDR6", "GEOIP", "RULE-SET"}
                or target not in names | {"DIRECT"} or options not in ([], ["no-resolve"])
                or (kind == "RULE-SET" and value not in providers)):
            raise ValueError("Invalid rule")
    return {"proxy-groups": groups, "rule-providers": providers, "rules": rules}


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[1]
    policy = convert((repo / "Stash-Complete.stoverride").read_bytes())
    (repo / "Clash-Verge-Rev.yaml").write_text(
        "# 由 scripts/clash_policy.py 从 Stash-Complete.stoverride 生成，勿直接编辑。\n"
        + yaml.safe_dump(policy, allow_unicode=True, sort_keys=False, width=160))
