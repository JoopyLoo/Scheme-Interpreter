"""Project 2 evaluator built on the Project 1 parse trees."""

from dataclasses import dataclass
import operator
from pathlib import Path
import sys
from typing import Callable

from SPP import (
    FALSE, NIL, TRUE, BoolLit, Cons, Ident, IntLit, Node, Parser, Scanner,
    SchemeError, StringLit, debug_token,
)


EOF = Ident('end-of-file')


class Environment(Node):
    def __init__(self, parent=None):
        self.parent = parent
        self.bindings = {}

    def scope_for(self, name):
        scope = self
        while scope is not None:
            if name in scope.bindings:
                return scope
            scope = scope.parent
        raise SchemeError(f'undefined variable {name}')

    def lookup(self, name):
        return self.scope_for(name).bindings[name]

    def define(self, name, value):
        self.bindings[name] = value

    def assign(self, name, value):
        self.scope_for(name).bindings[name] = value

    def print(self, column=0, regular=False):
        return '#{Environment}'


@dataclass(eq=False)
class BuiltIn(Node):
    name: str
    arity: int
    implementation: Callable[..., Node]

    def print(self, column=0, regular=False):
        return f'#{{Built-In Procedure {self.name}}}'

    def apply(self, values):
        if len(values) != self.arity:
            raise SchemeError(f'{self.name}: wrong number of arguments')
        return self.implementation(*values)


@dataclass(eq=False)
class Closure(Node):
    parameters: Node
    body: list
    environment: Environment

    def __post_init__(self):
        required, rest = split_list(self.parameters)
        formals = required if rest is NIL else [*required, rest]
        names = [symbol_name(formal) for formal in formals]
        if len(names) != len(set(names)):
            raise SchemeError('duplicate parameter')

    def print(self, column=0, regular=False):
        return '#{Procedure}'

    def apply(self, values):
        names, rest = split_list(self.parameters)
        if (
            len(values) < len(names)
            or (rest is NIL and len(values) != len(names))
        ):
            raise SchemeError('wrong number of arguments')
        call = Environment(self.environment)
        for name, value in zip(names, values):
            call.define(symbol_name(name), value)
        if rest is not NIL:
            remaining = NIL
            for value in reversed(values[len(names):]):
                remaining = Cons(value, remaining)
            call.define(symbol_name(rest), remaining)
        return evaluate_body(self.body, call)


class Unspecific(Node):
    def print(self, column=0, regular=False):
        return '#{Unspecific}'


UNSPECIFIC = Unspecific()
# The REPL suppresses definitions and prints the result of assignments.
VOID = Unspecific()


def split_list(expression):
    return expression.parts() if isinstance(expression, Cons) else ([], expression)


def proper_list(expression):
    items, tail = split_list(expression)
    if tail is not NIL:
        raise SchemeError('expected a proper list')
    return items


def symbol_name(expression):
    if not isinstance(expression, Ident):
        raise SchemeError('expected an identifier')
    return expression.name


def evaluate_body(expressions, environment):
    value = UNSPECIFIC
    for expression in expressions:
        value = evaluate(expression, environment)
    return value


def evaluate_cond(clauses, environment):
    clauses = [proper_list(clause) for clause in clauses]
    for index, clause in enumerate(clauses):
        if not clause:
            raise SchemeError('empty cond clause')
        test, *body = clause
        if isinstance(test, Ident) and test.name == 'else':
            if index != len(clauses) - 1 or not body:
                raise SchemeError('else must be the final cond clause and have a body')

    for test, *body in clauses:
        is_else = isinstance(test, Ident) and test.name == 'else'
        value = TRUE if is_else else evaluate(test, environment)
        if value is not FALSE:
            return evaluate_body(body, environment) if body else value
    return UNSPECIFIC


def evaluate_let(bindings, body, environment):
    initializers = {}
    for binding in proper_list(bindings):
        pair = proper_list(binding)
        if len(pair) != 2:
            raise SchemeError('invalid let binding')
        name, value = pair
        name = symbol_name(name)
        if name in initializers:
            raise SchemeError(f'duplicate let binding {name}')
        initializers[name] = value
    scope = Environment(environment)
    for name, value in initializers.items():
        scope.define(name, evaluate(value, environment))
    return evaluate_body(body, scope)


def apply_procedure(procedure, values):
    if not isinstance(procedure, (BuiltIn, Closure)):
        raise SchemeError('expected a procedure')
    return procedure.apply(values)


def evaluate(expression, environment):
    if isinstance(expression, (BoolLit, IntLit, StringLit)):
        return expression
    if isinstance(expression, Ident):
        return environment.lookup(expression.name)
    if not isinstance(expression, Cons):
        raise SchemeError('invalid expression')

    operator, *operands = proper_list(expression)
    keyword = operator.name if isinstance(operator, Ident) else None
    match keyword, operands:
        case 'quote', [datum]:
            return datum
        case 'begin', body if body:
            return evaluate_body(body, environment)
        case 'if', [test, consequent, alternate]:
            branch = alternate if evaluate(test, environment) is FALSE else consequent
            return evaluate(branch, environment)
        case 'cond', clauses if clauses:
            return evaluate_cond(clauses, environment)
        case 'let', [bindings, *body] if body:
            return evaluate_let(bindings, body, environment)
        case 'lambda', [parameters, *body] if body:
            return Closure(parameters, body, environment)
        case 'define', [Cons() as signature, *body] if body:
            name = symbol_name(signature.car)
            environment.define(name, Closure(signature.cdr, body, environment))
            return VOID
        case 'define', [name, value]:
            environment.define(symbol_name(name), evaluate(value, environment))
            return VOID
        case 'set!', [name, value]:
            environment.assign(symbol_name(name), evaluate(value, environment))
            return UNSPECIFIC
        case _:
            if keyword in Cons.strategies:
                raise SchemeError(f'invalid {keyword} form')
            procedure = evaluate(operator, environment)
            values = [evaluate(operand, environment) for operand in operands]
            return apply_procedure(procedure, values)


def require_pair(value, name):
    if not isinstance(value, Cons):
        raise SchemeError(f'argument of {name} is not a pair')
    return value


def car(value):
    return require_pair(value, 'car').car


def cdr(value):
    return require_pair(value, 'cdr').cdr


def set_car(pair, value):
    require_pair(pair, 'set-car!').set_car(value)
    return UNSPECIFIC


def set_cdr(pair, value):
    require_pair(pair, 'set-cdr!').cdr = value
    return UNSPECIFIC


def eq(left, right):
    if isinstance(left, Ident) and isinstance(right, Ident):
        return BoolLit(left.name == right.name)
    return BoolLit(left is right)


def numeric_operation(operation):
    def compute(left, right):
        if not isinstance(left, IntLit) or not isinstance(right, IntLit):
            raise SchemeError('invalid arguments')
        try:
            result = operation(left.value, right.value)
        except ZeroDivisionError as error:
            raise SchemeError('division by zero') from error
        except OverflowError as error:
            raise SchemeError('numeric result out of range') from error
        if isinstance(result, bool):
            return BoolLit(result)
        return IntLit(result)

    return compute


def scheme_apply(procedure, arguments):
    return apply_procedure(procedure, proper_list(arguments))


def scheme_eval(expression, environment):
    if not isinstance(environment, Environment):
        raise SchemeError('eval expects an environment')
    return evaluate(expression, environment)


class Interpreter:
    def __init__(self, input_stream, output_stream):
        self.parser = Parser(Scanner(input_stream))
        self.output = output_stream
        primitives = Environment()
        self.environment = Environment(primitives)
        self.install_builtins(primitives)
        self.evaluate_file(Path(__file__).with_name('ini.scm'), primitives)

    def install_builtins(self, environment):
        procedures = {
            'symbol?': (1, lambda value: BoolLit(isinstance(value, Ident))),
            'number?': (1, lambda value: BoolLit(isinstance(value, IntLit))),
            'procedure?': (1, lambda value: BoolLit(isinstance(value, (Closure, BuiltIn)))),
            'null?': (1, lambda value: BoolLit(value is NIL)),
            'pair?': (1, lambda value: BoolLit(isinstance(value, Cons))),
            'car': (1, car),
            'cdr': (1, cdr),
            'cons': (2, Cons),
            'set-car!': (2, set_car),
            'set-cdr!': (2, set_cdr),
            'eq?': (2, eq),
            'read': (0, self.read),
            'write': (1, self.write),
            'display': (1, self.display),
            'newline': (0, self.newline),
            'eval': (2, scheme_eval),
            'apply': (2, scheme_apply),
            'interaction-environment': (0, lambda: self.environment),
            'load': (1, self.load),
        }
        for name, operation in {
            'b+': operator.add, 'b-': operator.sub, 'b*': operator.mul,
            'b/': operator.truediv, 'b=': operator.eq, 'b<': operator.lt,
        }.items():
            procedures[name] = (2, numeric_operation(operation))
        for name, (arity, implementation) in procedures.items():
            environment.define(name, BuiltIn(name, arity, implementation))

    def evaluate_file(self, path, environment):
        try:
            with path.open(encoding='utf-8') as source:
                parser = Parser(Scanner(source))
                while (expression := parser.parseExp()) is not None:
                    evaluate(expression, environment)
        except (OSError, UnicodeError) as error:
            raise SchemeError(f'could not read file {path}') from error

    def load(self, filename):
        if not isinstance(filename, StringLit):
            raise SchemeError('load expects a string filename')
        self.evaluate_file(Path(filename.value), self.environment)
        return UNSPECIFIC

    def read(self):
        expression = self.parser.parseExp()
        return EOF if expression is None else expression

    def write(self, value):
        self.output.write(value.print())
        self.output.flush()
        return UNSPECIFIC

    def display(self, value):
        if not isinstance(value, StringLit):
            return self.write(value)
        self.output.write(value.value)
        self.output.flush()
        return UNSPECIFIC

    def newline(self):
        self.output.write('\n')
        self.output.flush()
        return UNSPECIFIC

    def run(self):
        while True:
            print('> ', end='', file=self.output, flush=True)
            expression = self.parser.parseExp()
            if expression is None:
                return 0
            try:
                result = evaluate(expression, self.environment)
                if result is not VOID:
                    print(result.print(), file=self.output)
            except (SchemeError, RecursionError) as error:
                print(f'Error: {error}', file=sys.stderr)


def main():
    args = sys.argv[1:]
    if args not in ([], ['-d']):
        print('usage: python Scheme4101.py [-d]', file=sys.stderr)
        return 2

    try:
        if args:
            scanner = Scanner(sys.stdin)
            while (token := scanner.getNextToken()) is not None:
                print(debug_token(token))
            return 0

        return Interpreter(sys.stdin, sys.stdout).run()
    except (SchemeError, RecursionError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
