import json, urllib.request, uuid, os, time, sys

CONFIG = {
  "capabilities": {
    "include_hierarchy": True,
    "include_inline_objects": True,
    "include_char_details": True,
    "include_image_data": True,
    "include_table_structure": True,
    "pages": True,
    "title_tree": True,
    "table_view": "html"
  },
  "config": {
    "force_engine": "textin",
    "engine_params": {"parse_mode": "vlm"}
  }
}

def parse(pdf_bytes, filename, timeout=300):
    boundary = "----WB" + uuid.uuid4().hex
    parts=[]
    def add(name, value, filename=None, ctype=None):
        parts.append(f"--{boundary}\r\n".encode())
        if filename:
            parts.append(f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode())
            parts.append(f"Content-Type: {ctype or 'application/octet-stream'}\r\n\r\n".encode())
            parts.append(value if isinstance(value,bytes) else value.encode())
        else:
            parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
            parts.append((value if isinstance(value,str) else json.dumps(value)).encode())
        parts.append(b"\r\n")
    add("file", pdf_bytes, filename, "application/pdf")
    add("config", json.dumps(CONFIG,ensure_ascii=False))
    parts.append(f"--{boundary}--\r\n".encode())
    body=b"".join(parts)
    req=urllib.request.Request("https://api.textin.com/api/v1/agent/parse/sync", data=body,
        headers={"Content-Type":f"multipart/form-data; boundary={boundary}","User-Agent":"WorkBuddyResearch/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

os.makedirs("data/parsed",exist_ok=True)
items=json.load(open("data/final20.json",encoding="utf-8"))
results=[]
for i,x in enumerate(items,1):
    fn=x["local"]; out=f"data/parsed/{i:02d}.json"; mdout=f"data/parsed/{i:02d}.md"
    if os.path.exists(out) and os.path.exists(mdout):
        print(f"{i:2d} SKIP already parsed",flush=True); 
        results.append({"i":i,"status":"cached"}); continue
    try:
        pdf=open(fn,"rb").read()
        resp=parse(pdf, os.path.basename(fn))
        if resp.get("code")!=200:
            print(f"{i:2d} API code {resp.get('code')} {resp.get('message')}",flush=True)
            results.append({"i":i,"status":"error","msg":str(resp.get('message'))}); continue
        d=resp["data"]
        md=d.get("markdown","")
        # VLM verification: count image-description tags
        vlm_tags=md.count("<description>")
        rec={"i":i,"title":x["title"],"local":fn,
             "vlm_mode":"vlm","ocr_enabled":True,
             "schema":d.get("schema_version"),"pages":d.get("success_count"),
             "title_tree":d.get("title_tree",[]),"elements_count":len(d.get("elements",[])),
             "vlm_image_desc_tags":vlm_tags,"markdown_len":len(md),
             "file_id":d.get("file_id"),"job_id":d.get("job_id")}
        json.dump({"response":resp,"meta":rec},open(out,"w",encoding="utf-8"),ensure_ascii=False)
        open(mdout,"w",encoding="utf-8").write(md)
        results.append({"i":i,"status":"ok",**rec})
        print(f"{i:2d} OK pages={rec['pages']} mdlen={len(md)} VLMtags={vlm_tags} | {x['title'][:45]}",flush=True)
    except Exception as e:
        print(f"{i:2d} ERR {type(e).__name__} {str(e)[:80]}",flush=True)
        results.append({"i":i,"status":"error","msg":str(e)[:120]})
    time.sleep(0.5)

json.dump(results,open("data/parse_results.json","w",encoding="utf-8"),ensure_ascii=False,indent=2)
print("PARSED OK:",sum(1 for r in results if r['status']=='ok'),"/",len(items))
