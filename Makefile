PYTHON ?= python3
MODULES = Scheme4101.py SPP.py

.PHONY: all clean veryclean

all:
	$(PYTHON) -m compileall -q $(MODULES)

clean:
	rm -f *~

veryclean: clean
	rm -rf __pycache__
