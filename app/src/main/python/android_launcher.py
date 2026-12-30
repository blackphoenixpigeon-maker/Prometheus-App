import os, threading

def boot_all(android_files_dir: str) -> None:
    os.environ["HOME"] = android_files_dir
    universe_dir = os.path.join(android_files_dir, "entity_universe")
    os.makedirs(universe_dir, exist_ok=True)
    import entity_core, observer_ui, ariadne_sibling
    for mod in (entity_core, observer_ui, ariadne_sibling):
        if hasattr(mod, "BASE_DIR"):
            mod.BASE_DIR = universe_dir
    threading.Thread(target=entity_core.main, daemon=True).start()
    threading.Thread(target=observer_ui.main, daemon=True).start()
    threading.Thread(target=ariadne_sibling.run_sibling, daemon=True).start()
