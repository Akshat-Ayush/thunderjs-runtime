import io
import unittest

from thunderjs import Interpreter, explain_source, format_ast
from thunderjs.cli import execute_with_stats
from thunderjs.thunderjs import Lexer, Parser


def run_js(source: str) -> str:
    output = io.StringIO()
    Interpreter(stdout=output).run(source)
    return output.getvalue()


class VisibleHackathonTests(unittest.TestCase):
    def test_odd_even(self):
        self.assertEqual(run_js('''
            let num = 7;
            if (num % 2 === 0) console.log(num + " is Even");
            else console.log(num + " is Odd");
        '''), "7 is Odd\n")

    def test_triangle(self):
        self.assertEqual(run_js('''
            for (let i = 1; i <= 5; i++) {
                let row = "";
                for (let j = 1; j <= i; j++) row += "*";
                console.log(row);
            }
        '''), "*\n**\n***\n****\n*****\n")

    def test_armstrong(self):
        self.assertEqual(run_js('''
            function isArmstrong(num) {
                let temp = num;
                let sum = 0;
                while (temp > 0) {
                    let digit = temp % 10;
                    sum += digit ** 3;
                    temp = Math.floor(temp / 10);
                }
                return sum === num;
            }
            console.log(isArmstrong(153));
            console.log(isArmstrong(123));
        '''), "true\nfalse\n")

    def test_array_reverse(self):
        self.assertEqual(run_js('''
            let arr = [1, 2, 3, 4, 5];
            let reversed = [...arr].reverse();
            console.log("Original: " + arr.join(", "));
            console.log("Reversed: " + reversed.join(", "));
        '''), "Original: 1, 2, 3, 4, 5\nReversed: 5, 4, 3, 2, 1\n")

    def test_palindrome(self):
        self.assertEqual(run_js('''
            let str = "racecar";
            let reversed = str.split("").reverse().join("");
            if (str === reversed) console.log(str + " is a Palindrome");
            else console.log(str + " is not a Palindrome");
        '''), "racecar is a Palindrome\n")


class FeatureTests(unittest.TestCase):
    def test_array_callbacks_and_arrows(self):
        self.assertEqual(run_js('''
            const nums = [1, 2, 3, 4, 5];
            console.log(nums.map(x => x * 2).join(","));
            console.log(nums.filter(x => x % 2 === 0).join(","));
            console.log(nums.reduce((sum, x) => sum + x, 0));
            console.log(nums.find(x => x > 3));
            console.log(nums.some(x => x === 5));
            console.log(nums.every(x => x > 0));
        '''), "2,4,6,8,10\n2,4\n15\n4\ntrue\ntrue\n")

    def test_array_mutation(self):
        self.assertEqual(run_js('''
            let a = [2, 3];
            a.unshift(1); a.push(4); console.log(a.join("-"));
            console.log(a.shift(), a.pop(), a.length);
            a.splice(1, 1, 9, 8); console.log(a.join(","));
        '''), "1-2-3-4\n1 4 2\n2,9,8\n")

    def test_strings(self):
        self.assertEqual(run_js('''
            let s = "  Hello World  ".trim();
            console.log(s.toUpperCase());
            console.log(s.replace("World", "JS"));
            console.log(s.slice(0, 5), s.includes("World"));
            console.log("a-b-c".split("-").reverse().join(""));
        '''), "HELLO WORLD\nHello JS\nHello true\ncba\n")

    def test_objects_spread_and_members(self):
        self.assertEqual(run_js('''
            const user = { name: "Mira", score: 8 };
            const copy = { ...user, score: 10 };
            copy.active = true;
            console.log(copy.name, copy.score, copy.active);
        '''), "Mira 10 true\n")

    def test_control_flow(self):
        self.assertEqual(run_js('''
            let result = "";
            for (let i = 0; i < 6; i++) {
                if (i === 2) continue;
                if (i === 5) break;
                result += i;
            }
            let x = 2;
            switch (x) { case 1: result += "a"; break; case 2: result += "b"; break; default: result += "z"; }
            console.log(result);
        '''), "0134b\n")

    def test_for_of_and_destructuring(self):
        self.assertEqual(run_js('''
            let total = 0;
            for (const value of [2, 4, 6]) total += value;
            const [first, ...rest] = [10, 20, 30];
            console.log(total, first, rest.join(","));
        '''), "12 10 20,30\n")

    def test_coercion_and_types(self):
        self.assertEqual(run_js('''
            console.log(7 == "7", 7 === "7");
            console.log(Number("12") + 3, String(false), Boolean([]));
            console.log(typeof undefined, typeof null, typeof function() {});
        '''), "true false\n15 false true\nundefined object function\n")

    def test_do_while_and_ternary(self):
        self.assertEqual(run_js('''
            let n = 0; let out = "";
            do { out += n; n++; } while (n < 3);
            console.log(out, n === 3 ? "done" : "bad");
        '''), "012 done\n")

    def test_math_date_number_and_object_helpers(self):
        self.assertEqual(run_js('''
            console.log((0.1 + 0.2).toFixed(2));
            const date = new Date("2024-01-15T00:00:00+00:00");
            console.log(date.getFullYear(), date.getMonth(), date.getDate());
            const item = { a: 1, b: 2 };
            console.log(Object.keys(item).join(","), Object.values(item).join(","));
            console.log(Array.isArray([]), Math.max(3, 9, 4));
        '''), "0.30\n2024 0 15\na,b 1,2\ntrue 9\n")

    def test_explain_mode(self):
        output = io.StringIO()
        explain_source('let answer = 6 * 7; console.log(answer);', output)
        text = output.getvalue()
        self.assertIn("=== 1. TOKENS ===", text)
        self.assertIn("=== 2. ABSTRACT SYNTAX TREE ===", text)
        self.assertIn("Declare variables", text)
        self.assertTrue(text.endswith("42\n"))

    def test_ast_formatter(self):
        ast = Parser(Lexer("console.log(1);").tokenize()).program()
        rendered = format_ast(ast)
        self.assertIn('"type": "program"', rendered)
        self.assertIn('"type": "call"', rendered)

    def test_execution_stats(self):
        output = io.StringIO()
        stats = execute_with_stats("console.log(2 + 3);", output)
        self.assertEqual(output.getvalue(), "5\n")
        self.assertGreater(stats["tokens"], 0)
        self.assertGreaterEqual(stats["total_ms"], 0)


if __name__ == "__main__":
    unittest.main()
