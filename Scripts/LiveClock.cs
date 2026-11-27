using UnityEngine;
using TMPro;

/// <summary>
/// Живые часы на дисплее панели управления.
/// Показывает прошедшее время с момента нажатия Play (и растёт, как таймер).
/// Вместо времени сюда же можно выводить значения датчиков (см. PanelController).
/// </summary>
public class LiveClock : MonoBehaviour
{
    [Tooltip("3D текст-дисплей (TextMeshPro) на панели")]
    public TMP_Text display;

    [Tooltip("Показывать время, а не значения датчиков")]
    public bool showTime = true;

    private void Update()
    {
        if (display == null) return;

        if (showTime)
        {
            int total = Mathf.FloorToInt(Time.time);
            int mm = total / 60;
            int ss = total % 60;
            display.text = string.Format("{0:00}:{1:00}", mm, ss);
        }
        // Если showTime == false, текст обновляет только PanelController,
        // поэтому здесь ничего не трогаем.
    }
}