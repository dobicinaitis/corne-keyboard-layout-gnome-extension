UUID := keyboard-layout@dobicinaitis.dev
EXT  := extension/$(UUID)
DEST := $(HOME)/.local/share/gnome-shell/extensions/$(UUID)

.PHONY: build install uninstall pack dev

# Regenerate per-layer SVGs from keymap/layers.json and compile the schema.
build:
	python3 tools/build_layers.py
	glib-compile-schemas $(EXT)/schemas

# Symlink into GNOME's extension dir (log out/in once on Wayland to discover it).
install: build
	mkdir -p $(dir $(DEST))
	ln -sfn $(abspath $(EXT)) $(DEST)
	@echo "Installed. Then: gnome-extensions enable $(UUID)"

uninstall:
	rm -f $(DEST)

pack: build
	gnome-extensions pack --force --extra-source=layers --out-dir=dist $(EXT)

# Nested shell for testing without logging out (needs mutter-dev-bin).
dev: build
	./tools/dev.sh
