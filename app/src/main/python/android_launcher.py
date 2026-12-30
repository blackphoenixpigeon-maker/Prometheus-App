import os, threading
_S=False
def boot_all(d):
 global _S
 if _S: return
 _S=True; os.environ["HOME"]=d; u=os.path.join(d,"entity_universe"); os.makedirs(u,exist_ok=True)
 import entity_core, observer_ui, ariadne_sibling
 for m in (entity_core, observer_ui, ariadne_sibling):
  if hasattr(m,"BASE_DIR"): m.BASE_DIR=u
 threading.Thread(target=entity_core.main,daemon=True).start(); threading.Thread(target=observer_ui.main,daemon=True).start(); threading.Thread(target=ariadne_sibling.run_sibling,daemon=True).start()