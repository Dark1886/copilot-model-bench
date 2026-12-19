#!/usr/bin/env python3
"""Create a new task folder from a working template.

    python tools/new_task.py my_stale_cache_bug                      # Python, core tier
    python tools/new_task.py my_report_bug --lang csharp --tier hard --project Reports

The template contains a tiny example (an add() bug) that already passes --selfcheck,
so you can see the moving parts before replacing them with your real issue.
"""
import argparse
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.lstrip("\n"))


def python_task(d):
    write(os.path.join(d, "workspace", "calc.py"), '''
def add(a, b):
    """Return the sum of a and b."""
    return a - b
''')
    write(os.path.join(d, "workspace", "tests", "test_calc.py"), '''
import unittest

from calc import add


class CalcTests(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(add(0, 0), 0)


if __name__ == "__main__":
    unittest.main()
''')
    write(os.path.join(d, "reference", "calc.py"), '''
def add(a, b):
    """Return the sum of a and b."""
    return a + b
''')
    write(os.path.join(d, "grader", "test_calc_hidden.py"), '''
import unittest

from calc import add


class HiddenCalcTests(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(add(2, 3), 5)

    def test_negative(self):
        self.assertEqual(add(-2, -3), -5)
''')


def csharp_task(d, project):
    os.makedirs(os.path.join(d, "workspace"), exist_ok=True)
    shutil.copy(os.path.join(ROOT, "csharp", "Directory.Build.props"), os.path.join(d, "workspace"))
    write(os.path.join(d, "workspace", "src", project, project + ".csproj"), '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <RootNamespace>%s</RootNamespace>
  </PropertyGroup>
</Project>
''' % project)
    calc_bug = '''
namespace %s;

public static class Calculator
{
    public static int Add(int a, int b) => a - b;
}
''' % project
    write(os.path.join(d, "workspace", "src", project, "Calculator.cs"), calc_bug)
    write(os.path.join(d, "reference", "src", project, "Calculator.cs"), calc_bug.replace("a - b", "a + b"))
    tests = os.path.join(d, "workspace", "tests", project + ".Tests")
    write(os.path.join(tests, project + ".Tests.csproj"), '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../../src/%s/%s.csproj" />
  </ItemGroup>
</Project>
''' % (project, project))
    write(os.path.join(tests, "Program.cs"), '''
// Run the tests with:  dotnet run --project tests/%s.Tests
return MiniTestRunner.Run(typeof(Program).Assembly, args);
''' % project)
    write(os.path.join(tests, "CalculatorTests.cs"), '''
using %s;

public class CalculatorTests
{
    [Test]
    public void Zero() => Assert.Equal(0, Calculator.Add(0, 0));
}
''' % project)
    shutil.copy(os.path.join(ROOT, "csharp", "MiniTest.cs"), tests)
    hidden = os.path.join(d, "grader", "HiddenTests")
    write(os.path.join(hidden, "HiddenTests.csproj"), '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../src/%s/%s.csproj" />
  </ItemGroup>
</Project>
''' % (project, project))
    write(os.path.join(hidden, "Program.cs"), "return MiniTestRunner.Run(typeof(Program).Assembly, args);\n")
    write(os.path.join(hidden, "HiddenCalculatorTests.cs"), '''
using %s;

public class HiddenCalculatorTests
{
    [Test]
    public void Positive() => Assert.Equal(5, Calculator.Add(2, 3));

    [Test]
    public void Negative() => Assert.Equal(-5, Calculator.Add(-2, -3));
}
''' % project)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", help="short snake_case name, e.g. stale_cache_bug")
    ap.add_argument("--lang", choices=["python", "csharp"], default="python")
    ap.add_argument("--tier", choices=["core", "hard"], default="core")
    ap.add_argument("--project", default="App", help="C# project name (default App)")
    args = ap.parse_args()

    if not re.fullmatch(r"[a-z0-9_]+", args.name):
        sys.exit("Use lowercase letters, digits and underscores only.")
    prefix = "u"  # u = user task; keeps them apart from the built-in t*/h* tasks
    existing = [n for n in os.listdir(os.path.join(ROOT, "tasks")) if re.match(r"u\d\d_", n)]
    number = 1 + max([int(n[1:3]) for n in existing] or [0])
    task_id = "%s%02d_%s" % (prefix, number, args.name)
    d = os.path.join(ROOT, "tasks", task_id)
    if os.path.exists(d):
        sys.exit("%s already exists" % d)

    if args.lang == "python":
        python_task(d)
        test_cmd = "python -m unittest discover -s tests"
    else:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", args.project):
            sys.exit("--project must be a simple identifier like Reports")
        csharp_task(d, args.project)
        test_cmd = "dotnet run --project tests/%s.Tests" % args.project

    write(os.path.join(d, "prompt.md"),
          "REPLACE ME: describe the problem the way the original ticket did (symptoms, not the fix). "
          "Say what must not change, e.g. public APIs and existing tests. "
          "Make sure `%s` passes before you finish.\n" % test_cmd)
    meta = {"title": "REPLACE ME", "category": "bug fix", "difficulty": "medium",
            "tier": args.tier, "lang": args.lang,
            "max_credits": 40 if args.tier == "core" else 100,
            "timeout": 900 if args.tier == "core" else 1800}
    if args.lang == "csharp":
        meta["grader_project"] = "HiddenTests"
    write(os.path.join(d, "task.json"), json.dumps(meta, indent=2) + "\n")

    print("Created tasks/%s" % task_id)
    print("Next: replace the example code, prompt.md and task.json, then run:")
    print("  python bench.py --selfcheck --tasks %s" % task_id[:3])


if __name__ == "__main__":
    main()
