LATEXMK := latexmk -r latexmkrc

.PHONY: all final watch clean distclean

all:
	$(LATEXMK) main.tex

# Submission build (AD-21): fails while \todo{} or \prov{} markers remain.
final:
	@if grep -rnE '\\(todo|prov)\{|\\provnote([^}a-zA-Z]|$$)' --include='*.tex' main.tex sections tables figures \
	  | grep -vE '^[^:]+:[0-9]+:[[:space:]]*(%|\\newcommand|\\DeclareRobustCommand)'; then \
	  echo "final: pending or provisional values remain (see above); replace them with bench results (AD-21)"; exit 1; fi
	$(LATEXMK) main.tex

watch:
	$(LATEXMK) -pvc -view=none main.tex

clean:
	$(LATEXMK) -c main.tex

distclean:
	$(LATEXMK) -C main.tex
	rm -rf build
