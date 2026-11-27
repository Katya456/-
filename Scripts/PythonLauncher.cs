using System.Diagnostics;
using System.IO;
using UnityEngine;
// однозначный Debug (против System.Diagnostics.Debug)
using Debug = UnityEngine.Debug;

/// <summary>
/// Автоматический запуск Python-раннера (runner.py) при запуске сцены.
/// Игроку не нужно открывать терминал — Unity сама поднимает раннер в фоне.
///
/// Работает, пока на машине установлен Python (запуск через "py").
/// Путь к папке раннера задаётся в поле workerDir (иначе — папка рядом с exe).
/// </summary>
public class PythonLauncher : MonoBehaviour
{
    [Header("Путь к Python-проекту")]
    [Tooltip("Подпапка рядом с exe игры, где лежит runner.py. Пусто — берём рабочую папку (Data/../pump_ai).")]
    public string workerDir = "";

    [Tooltip("Запускать раннер сразу при старте сцены?")]
    public bool launchOnStart = true;

    private Process _proc;

    private void Start()
    {
        if (launchOnStart) LaunchRunner();
    }

    /// <summary>Запускает runner.py в фоне (без окна). Вызывается по кнопке или при старте.</summary>
    public void LaunchRunner()
    {
        if (IsRunning()) return; // уже запущен — не дублируем

        string dir = ResolveDir();
        if (!File.Exists(Path.Combine(dir, "runner.py")))
        {
            Debug.LogWarning("[PythonLauncher] runner.py не найден в: " + dir);
            return;
        }

        try
        {
            var psi = new ProcessStartInfo
            {
                FileName = "py",
                Arguments = "runner.py",
                WorkingDirectory = dir,
                CreateNoWindow = true,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true
            };
            _proc = Process.Start(psi);
            Debug.Log("[PythonLauncher] раннер запущен (pid " + _proc.Id + ")");
        }
        catch (System.Exception e)
        {
            Debug.LogWarning("[PythonLauncher] не удалось запустить раннер: " + e.Message);
        }
    }

    /// <summary>Останавливает раннер (вызывается при выходе или по кнопке).</summary>
    public void StopRunner()
    {
        if (_proc != null && !_proc.HasExited)
        {
            try { _proc.Kill(); } catch { }
            _proc = null;
            Debug.Log("[PythonLauncher] раннер остановлен");
        }
    }

    private bool IsRunning()
    {
        return _proc != null && !_proc.HasExited;
    }

    private string ResolveDir()
    {
        // 1) если поле workerDir заполнено — берём его
        if (!string.IsNullOrEmpty(workerDir))
        {
            if (Directory.Exists(workerDir)) return workerDir;
            // можно задать относительно exe
            string rel = Path.Combine(Application.dataPath, "..", workerDir);
            rel = Path.GetFullPath(rel);
            if (Directory.Exists(rel)) return rel;
        }
        // 2) в собранной игре: рядом с exe (Application.dataPath/..) в подпапке "pump_ai"
        string exeDir = Path.GetDirectoryName(Application.dataPath); // папка с .exe
        string[] candidates = { "pump_ai", "pumpai", "python" };
        foreach (var sub in candidates)
        {
            string c = Path.Combine(exeDir, sub);
            if (Directory.Exists(c) && File.Exists(Path.Combine(c, "runner.py")))
                return c;
        }
        // 3) рядом с exe без подпапки
        if (exeDir != null && Directory.Exists(exeDir) && File.Exists(Path.Combine(exeDir, "runner.py")))
            return exeDir;
        // 4) в редакторе Unity: папка проекта (безопасный дефолт)
        return Path.Combine(Application.dataPath, "..");
    }

    /// <summary>Статический помощник: папка с runner.py (pump_ai рядом с exe,
    /// иначе папка проекта). Используется GameManager/PanelController для путей exchange.</summary>
    public static string ResolveDataDirectory()
    {
        string exeDir = System.AppDomain.CurrentDomain.BaseDirectory;
        string[] candidates = { "pump_ai", "pumpai", "python", "" };
        foreach (var sub in candidates)
        {
            string c = string.IsNullOrEmpty(sub)
                ? exeDir
                : Path.Combine(exeDir, sub);
            if (File.Exists(Path.Combine(c, "runner.py")))
                return c;
        }
        // редактор: папка проекта (Assets/..)
        string projectRoot = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
        foreach (var sub in candidates)
        {
            string c = string.IsNullOrEmpty(sub)
                ? projectRoot
                : Path.Combine(projectRoot, sub);
            if (File.Exists(Path.Combine(c, "runner.py")))
                return c;
        }
        return projectRoot;
    }

    private void OnApplicationQuit()
    {
        StopRunner();
    }
}