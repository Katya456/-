using System;
using System.IO;
using UnityEngine;
using TMPro;

/// <summary>
/// Управляет панелью управления насосом по данным из state.json,
/// который пишет Python-раннер (runner.py) из проекта Pump_AI.
///
/// Что делает каждый кадр:
///  - поворачивает стрелки датчиков Q, H, N, VIB от значений из state.json;
///  - перекрашивает лампы на панели по статусу (green / yellow / red);
///  - показывает время или значения датчиков на дисплее.
/// </summary>
public class PanelController : MonoBehaviour
{
    [Header("Дисплей")]
    [Tooltip("TextMeshPro, куда выводить текст")]
    public TMP_Text display;

    [Header("Стрелки датчиков (вращаются по данным)")]
    public Transform needleQ;
    public Transform needleH;
    public Transform needleN;
    public Transform needleVIB;

    [Header("Лампы-шкала (горят по мере роста расхода Q)")]
    [Tooltip("Гирлянда из ламп Lamp_0..Lamp_4: чем больше расход, тем больше горит")]
    public GameObject[] levelLamps;

    [Header("Путь к данным")]
    [Tooltip("Путь к state.json. Пусто — берётся автоматически (pump_ai рядом с exe).")]
    public string statePath = "";

    private void Start()
    {
        if (string.IsNullOrEmpty(statePath))
        {
            string dir = PythonLauncher.ResolveDataDirectory();
            if (!string.IsNullOrEmpty(dir))
                statePath = Path.Combine(dir, "exchange", "state.json");
        }
    }

    // Пределы шкалы каждого прибора (углы стрелки: min..max градусов)
    private const float Q_MAX = 60f,  H_MAX = 40f, N_MAX = 8f, VIB_MAX = 12f;

    private StateData _state;
    private string _lastJson = "";

    [Serializable]
    private class StateData
    {
        public float n, theta, Q, H, N, vibration;
        public string status = "green";
        // остальные поля из state.json не нужны для анимации панели
    }

    private void Update()
    {
        ReadState();
        if (_state == null) return;

        MoveNeedle(needleQ, _state.Q, Q_MAX);
        MoveNeedle(needleH, _state.H, H_MAX);
        MoveNeedle(needleN, _state.N, N_MAX);
        MoveNeedle(needleVIB, _state.vibration, VIB_MAX);
        UpdateLevelLamps(_state.Q);
        UpdateDisplay();
    }

    /// <summary>Читает state.json только когда файл изменился.</summary>
    private void ReadState()
    {
        if (string.IsNullOrEmpty(statePath)) return;
        if (!System.IO.File.Exists(statePath)) return;

        string json = "";
        try
        {
            // Чтение с разрешением на запись другим процессом, чтобы раннер
            // (python) мог перезаписывать файл, пока Unity его читает.
            using (var fs = new FileStream(statePath, FileMode.Open,
                FileAccess.Read, FileShare.ReadWrite))
            using (var sr = new StreamReader(fs))
            {
                json = sr.ReadToEnd();
            }
        }
        catch (Exception)
        {
            return; // файл занят (Python только что писал) — пропустим кадр
        }

        if (json == _lastJson) return;   // не изменилось — не парсим заново
        _lastJson = json;

        try
        {
            _state = JsonUtility.FromJson<StateData>(json);
        }
        catch (Exception)
        {
            _state = null;
        }
    }

    /// <summary>Поворачивает стрелку: 0% -> angleMin, 100% -> angleMax (направо).</summary>
    private void MoveNeedle(Transform needle, float value, float max)
    {
        if (needle == null) return;

        float t = Mathf.Clamp01(value / max);       // 0..1
        float angle = Mathf.Lerp(-80f, 80f, t);     // отклонение стрелки от -80 до +80 градусов
        needle.localRotation = Quaternion.Euler(0, 0, angle);
    }

    /// <summary>Зажигает столько ламп из гирлянды, сколько «набралось» по расходу Q.</summary>
    private void UpdateLevelLamps(float q)
    {
        if (levelLamps == null || levelLamps.Length == 0) return;

        // 0 ламп при Q=0, все лампы при Q >= Q_MAX
        int lit = Mathf.RoundToInt(Mathf.Clamp01(q / Q_MAX) * levelLamps.Length);
        for (int i = 0; i < levelLamps.Length; i++)
        {
            if (levelLamps[i] != null)
                levelLamps[i].SetActive(i < lit);
        }
    }

    private void UpdateDisplay()
    {
        if (display == null) return;

        int total = Mathf.FloorToInt(Time.time);
        string time = string.Format("{0:00}:{1:00}", total / 60, total % 60);
        // Значения датчиков + статус
        display.text = string.Format(
            "Q {0:F1}  H {1:F1}\nN {2:F2}  V {3:F1}\n{4} ",
            _state.Q, _state.H, _state.N, _state.vibration, time);
    }
}