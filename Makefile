PYTHON ?= $(shell command -v python3.11 >/dev/null 2>&1 && echo python3.11 || echo python3)

.PHONY: demo test install

install:
	$(PYTHON) -m pip install -r demo/requirements.txt

demo:
	$(PYTHON) -m demo.run --offline

test:
	$(PYTHON) -m unittest discover -s demo/tests -v
