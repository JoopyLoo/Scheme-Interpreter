# CSC 4101 Project 2 — Scheme Interpreter

Group members are Isma Swati and Corbin Brescher.

Requires Python 3.10 or newer. Run `make`, then `python3 Scheme4101.py` from this directory. For a saved input file, use `python3 Scheme4101.py < test.scm`. The supplied skeleton’s `-d` scanner option is supported.

`SPP.py` contains the completed Project 1 scanner, parser, parse-tree classes, and pretty-printer. Its scanner accepts a stream so the top-level loop and `read` share a parser. Scheme lists use the original `Cons` and `Nil` classes. Pair mutation updates the associated printing strategy.

`Scheme4101.py` implements the Project 2 evaluator, special forms, and primitive procedures. Environments contain dictionaries linked to enclosing scopes. `Closure` and `BuiltIn` are separate parse-tree node classes. The interpreter loads the supplied `ini.scm` before the top-level loop. Both `ini.scm` and the supplied `fac.scm` are included in their original form.

All 14 supplied Project 2 samples match the Moodle Python 3.14 reference exactly. Arithmetic follows that reference’s Python operations, including floating-point division and integers larger than 32 bits. The handout mentions 32-bit integers but leaves rounding and overflow behavior unspecified. The supplied `ini.scm` includes a comment about its variadic subtraction implementation.

OpenAI Codex helped inspect the supplied resources, extend the group’s Project 1 source, prepare the Makefile and README, and verify the interpreter using the supplied tests and reference implementation.

To use the submission procedure in the handout, run `p_copy 2` from this directory on the course server.
