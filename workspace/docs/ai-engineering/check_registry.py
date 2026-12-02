import re,collections,sys
reg="docs/ai-engineering/ai-research-registry.tsv"
note="docs/ai-engineering/prompt-length-and-audit-agents-2026-evidence.md"
lines=[l.rstrip("\n").split("\t") for l in open(reg)]
hdr,body=lines[0],lines[1:]
fail=[]; ids=set(); urls=set()
kinds={"paper","industry","repo"}; statuses={"adopted","proposed","reference"}
for r in body:
    rid,date,kind,topic,finding,number,url,repo,stars,http,used,status=r
    if rid in ids: fail.append(f"dup id {rid}")
    ids.add(rid)
    if url in urls: fail.append(f"dup url {url}")
    urls.add(url)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date): fail.append(f"{rid} bad date {date}")
    if kind not in kinds: fail.append(f"{rid} bad kind {kind}")
    if status not in statuses: fail.append(f"{rid} bad status {status}")
    if not used: fail.append(f"{rid} no used_in")
    if kind=="repo":
        if not repo: fail.append(f"{rid} no repo")
        if not stars.isdigit(): fail.append(f"{rid} stars not int")
        if http not in {"200","301"}: fail.append(f"{rid} http {http}")
        if url!=f"https://github.com/{repo}": fail.append(f"{rid} url/repo mismatch")
    else:
        if not url.startswith("https://"): fail.append(f"{rid} url not https")
        if not finding: fail.append(f"{rid} empty finding")
        if repo or stars or http: fail.append(f"{rid} repo fields on non-repo")
note_urls=set(re.findall(r"https?://[^\s)\]|]+", open(note).read()))
reg_repo={r[6] for r in body if r[2]=="repo"}
reg_nonrepo={r[6] for r in body if r[2]!="repo"}
note_repo={u.rstrip('.,);') for u in note_urls if "github.com" in u}
missing_from_reg=sorted(u for u in note_urls if u not in urls and u.rstrip('.,);') not in urls)
missing_from_note=sorted(reg_nonrepo-note_urls)
repo_missing_from_note=sorted(reg_repo-note_repo)
print("rows:",len(body),"unique ids:",len(ids),"unique urls:",len(urls))
print("by kind:",dict(collections.Counter(r[2] for r in body)))
print("by topic:",dict(collections.Counter(r[3] for r in body)))
print("by status:",dict(collections.Counter(r[11] for r in body)))
print("used_in:",dict(collections.Counter(r[10] for r in body)))
print("note urls not in registry:",len(missing_from_reg),missing_from_reg[:5])
print("registry rows not cited in note:",len(missing_from_note),missing_from_note[:5])
print("registry repos not linked in note:",len(repo_missing_from_note))
print("VIOLATIONS:",len(fail))
for f in fail[:12]: print(" -",f)
sys.exit(1 if fail else 0)
