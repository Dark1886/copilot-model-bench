// MiniTest: a tiny dependency-free test runner, so the C# tasks need no NuGet packages.
// Mark public methods (sync or async Task) with [Test] in public classes with a parameterless constructor.
using System.Reflection;
using System.Text;

[AttributeUsage(AttributeTargets.Method)]
public sealed class TestAttribute : Attribute { }

public sealed class AssertFailedException : Exception
{
    public AssertFailedException(string message) : base(message) { }
}

public static class Assert
{
    public static void Equal<T>(T expected, T actual, string? because = null)
    {
        if (!EqualityComparer<T>.Default.Equals(expected, actual))
            throw new AssertFailedException($"Expected <{expected}> but was <{actual}>. {because}");
    }

    public static void NotEqual<T>(T notExpected, T actual, string? because = null)
    {
        if (EqualityComparer<T>.Default.Equals(notExpected, actual))
            throw new AssertFailedException($"Did not expect <{actual}>. {because}");
    }

    public static void True(bool condition, string? because = null)
    {
        if (!condition) throw new AssertFailedException("Expected true. " + because);
    }

    public static void False(bool condition, string? because = null)
    {
        if (condition) throw new AssertFailedException("Expected false. " + because);
    }

    public static void Contains(string expectedSubstring, string? actual, string? because = null)
    {
        if (actual is null || !actual.Contains(expectedSubstring, StringComparison.Ordinal))
            throw new AssertFailedException($"Expected \"{actual}\" to contain \"{expectedSubstring}\". {because}");
    }

    public static void DoesNotContain(string unexpected, string? actual, string? because = null)
    {
        if (actual is not null && actual.Contains(unexpected, StringComparison.Ordinal))
            throw new AssertFailedException($"Expected \"{actual}\" not to contain \"{unexpected}\". {because}");
    }

    public static TException Throws<TException>(Action action, string? because = null) where TException : Exception
    {
        try { action(); }
        catch (TException ex) { return ex; }
        catch (Exception ex)
        {
            throw new AssertFailedException($"Expected {typeof(TException).Name} but got {ex.GetType().Name}: {ex.Message}. {because}");
        }
        throw new AssertFailedException($"Expected {typeof(TException).Name} but nothing was thrown. {because}");
    }

    public static async Task<TException> ThrowsAsync<TException>(Func<Task> action, string? because = null) where TException : Exception
    {
        try { await action(); }
        catch (TException ex) { return ex; }
        catch (Exception ex)
        {
            throw new AssertFailedException($"Expected {typeof(TException).Name} but got {ex.GetType().Name}: {ex.Message}. {because}");
        }
        throw new AssertFailedException($"Expected {typeof(TException).Name} but nothing was thrown. {because}");
    }
}

public static class MiniTestRunner
{
    public static int Run(Assembly assembly, string[] args)
    {
        bool json = args.Contains("--json");
        int run = 0;
        var failed = new List<string>();
        var tests = assembly.GetTypes()
            .Where(t => t.IsClass && !t.IsAbstract && t.IsPublic)
            .SelectMany(t => t.GetMethods(BindingFlags.Public | BindingFlags.Instance)
                .Where(m => m.GetCustomAttribute<TestAttribute>() != null)
                .Select(m => (Type: t, Method: m)))
            .OrderBy(x => x.Type.Name).ThenBy(x => x.Method.Name);

        foreach (var (type, method) in tests)
        {
            run++;
            string name = $"{type.Name}.{method.Name}";
            try
            {
                object? instance = Activator.CreateInstance(type);
                object? result = method.Invoke(instance, null);
                if (result is Task task)
                {
                    if (!task.Wait(TimeSpan.FromSeconds(30)))
                        throw new AssertFailedException("timed out after 30s");
                }
                if (!json) Console.WriteLine($"PASS {name}");
            }
            catch (Exception ex)
            {
                var inner = ex is TargetInvocationException tie && tie.InnerException != null ? tie.InnerException : ex;
                if (inner is AggregateException agg && agg.InnerException != null) inner = agg.InnerException;
                failed.Add(method.Name);
                if (!json) Console.WriteLine($"FAIL {name}: {inner.GetType().Name}: {inner.Message}");
                else Console.Error.WriteLine($"FAIL {name}: {inner.GetType().Name}: {inner.Message}");
            }
        }

        if (json)
        {
            var sb = new StringBuilder();
            sb.Append("@@RESULT@@{\"run\": ").Append(run).Append(", \"bad\": ").Append(failed.Count)
              .Append(", \"skipped\": 0, \"failed_names\": [")
              .Append(string.Join(", ", failed.Select(f => "\"" + f.Replace("\"", "") + "\"")))
              .Append("]}");
            Console.WriteLine(sb.ToString());
        }
        else
        {
            Console.WriteLine($"\n{run - failed.Count}/{run} passed");
        }
        return failed.Count == 0 ? 0 : 1;
    }
}
