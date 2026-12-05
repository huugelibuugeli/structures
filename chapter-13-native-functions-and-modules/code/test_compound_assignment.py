import unittest
from unittest.mock import patch

from evaluator import evaluate, evaluate_source
from parser import parse, parse_expression
from tokenizer import tokenize


class CompoundAssignmentTests(unittest.TestCase):
    def test_parser_preserves_compound_operator_and_associativity(self):
        tree, rest = parse_expression(tokenize("x += y -= 1"))
        self.assertIsNone(rest[0]["tag"])
        self.assertEqual(tree["operator"], "+=")
        self.assertEqual(tree["expression"]["operator"], "-=")

    def test_arithmetic_operators_and_ordinary_assignment_regression(self):
        _, environment = evaluate_source('''
            a=1; a+=2;
            b=5; b-=2;
            c=3; c*=4;
            d=8; d/=2;
            text="hi"; text+="!";
            items=[1]; items += [2];
            ordinary=1; ordinary=4;
        ''')
        self.assertEqual(
            [environment[name] for name in ("a", "b", "c", "d", "text",
                                             "items", "ordinary")],
            [3, 3, 12, 4.0, "hi!", [1, 2], 4],
        )

    def test_chained_fields_and_local_assignment_rules(self):
        _, environment = evaluate_source('''
            object={"first":{"second":4}};
            object.first.second += 3;
            outer=10;
            function update() { outer += 2; return outer };
            result=update();
        ''')
        self.assertEqual(environment["object"]["first"]["second"], 7)
        self.assertEqual(environment["outer"], 10)
        self.assertEqual(environment["result"], 12)

    def test_invalid_target_is_rejected_before_rhs(self):
        for source in ("1 += input()", '"x" += input()'):
            with self.subTest(source=source), patch("builtins.input") as read:
                with self.assertRaises(ValueError):
                    evaluate_source(source, {})
                read.assert_not_called()
                
    def test_unbound_identifier_fails_before_rhs(self):
        environment = {}
        with patch("builtins.input") as read:
            with self.assertRaisesRegex(ValueError, "Unknown identifier: result"):
                evaluate_source("result += input()", environment)
            read.assert_not_called()
        self.assertNotIn("result", environment)

    def test_failed_rhs_does_not_write_target(self):
        environment = {"value": 4}
        with self.assertRaises(ZeroDivisionError):
            evaluate_source("value += 1/0", environment)
        self.assertEqual(environment["value"], 4)

    def test_exit_status_from_rhs_does_not_write_target(self):
        tree, _ = parse_expression(tokenize("value += 1"))
        tree["expression"] = {
            "tag": "exit",
            "expression": {"tag": "number", "value": 7},
        }
        environment = {"value": 4}
        self.assertEqual(evaluate(tree, environment), (7, "exit"))
        self.assertEqual(environment["value"], 4)

    def test_set_keeps_its_explicit_assignment_syntax(self):
        with self.assertRaises(SyntaxError):
            parse(tokenize("set value += 1"))


if __name__ == "__main__":
    unittest.main()
