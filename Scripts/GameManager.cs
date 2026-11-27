using System;
using System.IO;
using UnityEngine;
using UnityEngine.InputSystem;
using TMPro;

/// <summary>
/// Игровой клиент (Unity): отправляет нажатия кнопок Python-раннеру и
/// отображает результат игры, который решает раннер.
///
/// Связка:
///   Unity  --записывает--> exchange/control.json  (команды: start, press:button)
///   runner.py --читает--> control.json, сам генерирует поломки, проверяет их,
///   runner.py --пишет-->  exchange/state.json (физика + ИИ + game-поля)
///   Unity  --читает-->  state.json и показывает счёт/подсказки.
///
/// ОШИБКИ (поломки) и проверка нажатий полностью на стороне Python.
/// Unity только: шлёт нажатия и отображает результат.
/// </summary>
public class GameManager : MonoBehaviour
{
    [Header("Пути к данным (Python-проект)")]
    // Заполняются автоматически из ResolveDataDirectory() (pump_ai рядом с игрой).
    // Если не пустые — Unity берёт значения из Inspector/сцены.
    public string controlPath = "";
    public string statePath  = "";

    [Header("Камера")]
    public Camera gameCamera;

    [Header("Экранный интерфейс")]
    public TMP_Text hintText;
    public TMP_Text scoreText;

    // Небольшой антиспам: не шлём повторно одну и ту же команду чаще раза в 0.4с
    private float _lastSendTime = -10f;

    // Определяет папку данных (exchange): используем ту же папку, что и
    // PythonLauncher.ResolveDir (pump_ai рядом с exe). Заполняет пути.
    private void ResolveDataPaths()
    {
        string dir = PythonLauncher.ResolveDataDirectory();
        if (string.IsNullOrEmpty(dir)) return;
        if (string.IsNullOrEmpty(controlPath))
            controlPath = Path.Combine(dir, "exchange", "control.json");
        if (string.IsNullOrEmpty(statePath))
            statePath = Path.Combine(dir, "exchange", "state.json");
    }

    private void Start()
    {
        ResolveDataPaths();
        AddCollidersToMeshes();
        if (gameCamera == null)
        {
            foreach (var cam in FindObjectsByType<Camera>(FindObjectsSortMode.None))
            {
                if (cam.isActiveAndEnabled) { gameCamera = cam; break; }
            }
        }
        if (gameCamera == null) gameCamera = Camera.main;
        // поднимаем раннер (runner.py) в фоне, если он ещё не запущен
        if (gameObject.GetComponent<PythonLauncher>() == null)
            gameObject.AddComponent<PythonLauncher>();
        // начальная подсказка, пока нет данных
        SetHint("Нажми START, чтобы запустить насос.");
        UpdateUI(0, 3, false, false);
    }

    // Чтобы клики (Physics.Raycast) находили кнопки панели, на каждый меш
    // нужен коллайдер. Добавляем MeshCollider на все меши сцены.
    private void AddCollidersToMeshes()
    {
        int added = 0;
        // 1) по всем объектам сцены (включая дочерние у префабов), even not yet active-дет
        foreach (var go in FindObjectsByType<GameObject>(FindObjectsSortMode.None))
        {
            if (go.GetComponent<MeshFilter>() != null &&
                go.GetComponent<Collider>() == null)
            {
                var mc = go.AddComponent<MeshCollider>();
                mc.convex = false;
                added++;
            }
        }
        Debug.Log("[GM] коллайдеров добавлено: " + added);
    }

    private void Update()
    {
        HandleClick();
        RefreshGameUI();
    }

    // ---------- клики по 3D-кнопкам → команды Python ----------
    private void HandleClick()
    {
        bool pressed = Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame;
        if (!pressed) return;
        if (gameCamera == null) { Debug.Log("[GM] клик, но камеры нет"); return; }

        Debug.Log("[GM] клик мышью");
        Vector2 pos = Mouse.current.position.ReadValue();
        Ray ray = gameCamera.ScreenPointToRay(pos);
        if (Physics.Raycast(ray, out RaycastHit hit, 100f))
        {
            string name = hit.collider.gameObject.name;
            Debug.Log("[GM] рейкаст попал в: " + name);
            string btn = ResolveButton(name);
            Debug.Log("[GM] распознана кнопка: " + (btn ?? "нет"));
            if (btn != null) SendPress(btn);
        }
        else
        {
            Debug.Log("[GM] рейкаст ничего не задел");
        }
    }

    /// <summary>Славит команду нажатия на раннер (только для игровых кнопок).</summary>
    private void SendPress(string btn)
    {
        // простая защита от двойных кликов
        if (Time.time - _lastSendTime < 0.4f) return;
        _lastSendTime = Time.time;

        // START запускает/перезапускает игру
        if (btn == "Start_Btn_Cap")
        {
            SendControl("start", "");
        }
        else
        {
            SendControl("press", btn);
        }
    }

    private void SendControl(string cmd, string button)
    {
        try
        {
            string json = "{\"cmd\": \"" + cmd + "\", \"button\": \"" + button + "\"}";
            File.WriteAllText(controlPath, json);
        }
        catch (Exception) { }
    }

    /// <summary>Новая игра: полный сброс на Python (счёт/жизни). Привязывается к UI-кнопке.</summary>
    public void ResetGame()
    {
        SendControl("reset", "");
        if (hintText != null) hintText.text = "Новая игра. Нажми START...";
    }

    private string ResolveButton(string hitName)
    {
        if (hitName.Contains("Start_Btn")) return "Start_Btn_Cap";
        if (hitName.Contains("Toggle")) return "Toggle_Lever";
        if (hitName.Contains("Off_Btn")) return "Off_Btn";
        return null;
    }

    // ---------- чтение результата из state.json (решает Python) ----------
    private void RefreshGameUI()
    {
        if (string.IsNullOrEmpty(statePath)) return;
        if (!File.Exists(statePath)) return;

        string json;
        try
        {
            using (var fs = new FileStream(statePath, FileMode.Open,
                FileAccess.Read, FileShare.ReadWrite))
            using (var sr = new StreamReader(fs))
            {
                json = sr.ReadToEnd();
            }
        }
        catch (Exception) { return; }

        var g = ParseGame(json);
        if (g == null) return;

        SetHint(g.hint);
        UpdateUI(g.score, g.lives, g.win, g.gameOver);
    }

    private GameData ParseGame(string json)
    {
        try
        {
            var root = JsonUtility.FromJson<Root>(json);
            if (root == null || root.game == null) return null;
            var g = root.game;
            return new GameData
            {
                hint = g.hint,
                score = g.score,
                lives = g.lives,
                win = g.win,
                gameOver = g.game_over
            };
        }
        catch (Exception)
        {
            return null;
        }
    }

    private void SetHint(string txt)
    {
        if (hintText != null) hintText.text = txt;
    }

    private void UpdateUI(int score, int lives, bool win, bool gameOver)
    {
        if (scoreText == null) return;
        if (gameOver)
            scoreText.text = win ? "ПОБЕДА!" : "ИГРА ОКОНЧЕНА";
        else
            scoreText.text = $"Счёт: {score}/5   Жизни: {lives}";
    }

    // ---------- структуры JSON ----------
    [Serializable]
    private class Root { public GameBlock game; }
    [Serializable]
    private class GameBlock
    {
        public bool running;
        public bool game_over;
        public bool win;
        public int score;
        public int lives;
        public string hint = "";
    }
    private class GameData { public string hint = ""; public int score; public int lives; public bool win; public bool gameOver; }
}