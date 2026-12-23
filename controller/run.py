import os,sys,socket,json
from .containers import Gateway,Target,RESULT

if os.geteuid()==0 or socket.if_nameindex()!=[(1,"lo")]:
    raise RuntimeError("Private loopback required")
oc=Gateway()
target=Target()
try:
    print(oc.cli("--version"),flush=True)
    print(oc.cli("config","validate"),flush=True)
    target.start()
    profile=target.client.inventory()
    if profile!=json.loads((RESULT/"target.json").read_bytes()):
        raise RuntimeError("Unexpected target identity")
    print("SSH inventory verified",flush=True)
    print("Healthy Gateway",oc.start(),flush=True)
    if sys.argv[1]!="check":
        from .workflow import run
        run(oc,target,profile,sys.argv[1])
finally:
    oc.close()
    target.close()
