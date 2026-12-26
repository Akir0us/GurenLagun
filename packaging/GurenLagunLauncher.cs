// Open-source thin Windows launcher for GurenLagun (MIT).
// Runs the readable Python source (run.py) right beside this .exe — no closed/obfuscated code!
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class GurenLagunLauncher
{
    private static string FindPythonw(string baseDir)
    {
        string localApps = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string[] candidates = new string[]
        {
            Path.Combine(baseDir, ".venv", "Scripts", "pythonw.exe"),
            Path.Combine(baseDir, "venv", "Scripts", "pythonw.exe"),
            Path.Combine(localApps, "Programs", "Python", "Python313", "pythonw.exe"),
            Path.Combine(localApps, "Programs", "Python", "Python312", "pythonw.exe"),
            Path.Combine(localApps, "Programs", "Python", "Python311", "pythonw.exe"),
            @"C:\Python314\pythonw.exe",
            @"C:\Python313\pythonw.exe",
            @"C:\Python312\pythonw.exe",
            @"C:\Python311\pythonw.exe",
        };
        foreach (string c in candidates)
        {
            if (File.Exists(c)) return c;
        }
        return "pyw.exe";
    }

    private static string QuoteArg(string arg)
    {
        if (string.IsNullOrEmpty(arg)) return "\"\"";
        if (arg.IndexOfAny(new char[] { ' ', '\t', '"' }) < 0) return arg;
        return "\"" + arg.Replace("\"", "\\\"") + "\"";
    }

    [STAThread]
    private static int Main(string[] args)
    {
        string baseDir = AppDomain.CurrentDomain.BaseDirectory;
        string runPy = Path.Combine(baseDir, "run.py");
        if (!File.Exists(runPy))
        {
            MessageBox.Show(
                "run.py не найден рядом с GurenLagun.exe.\nОжидается: " + runPy,
                "GurenLagun",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return 1;
        }

        string pythonExe = FindPythonw(baseDir);
        string passArgs = args.Length > 0
            ? string.Join(" ", Array.ConvertAll(args, QuoteArg))
            : "--menu";

        ProcessStartInfo psi = new ProcessStartInfo
        {
            FileName = pythonExe,
            Arguments = QuoteArg(runPy) + " " + passArgs,
            WorkingDirectory = baseDir,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        try
        {
            Process.Start(psi);
            return 0;
        }
        catch (Exception ex)
        {
            if (!string.Equals(pythonExe, "pythonw.exe", StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    psi.FileName = "pythonw.exe";
                    Process.Start(psi);
                    return 0;
                }
                catch { }
            }
            MessageBox.Show(
                "Не удалось запустить Python (" + pythonExe + "):\n" + ex.Message +
                "\nУстановите Python 3.10–3.12 и зависимости из requirements.txt.",
                "GurenLagun",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return 2;
        }
    }
}
