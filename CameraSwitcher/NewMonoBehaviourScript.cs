using UnityEngine;

public class CameraSwitcher : MonoBehaviour
{
    public Camera steeringCamera;
    public Camera pumpCamera;

    // При запуске включаем ОДНУ камеру (панель) и выключаем вторую,
    // чтобы состояние было предсказуемым, а не зависело от того,
    // какие камеры включены в редакторе.
    private void Start()
    {
        SwitchTo(steeringCamera, pumpCamera);
    }

    // Метод, который мы привяжем к кнопке
    public void SwitchCamera()
    {
        // Если активна камера руля, выключаем её и включаем камеру насоса
        if (steeringCamera.enabled)
        {
            SwitchTo(pumpCamera, steeringCamera);
        }
        // Иначе делаем наоборот
        else
        {
            SwitchTo(steeringCamera, pumpCamera);
        }
    }

    // Включает камеру «on», у всех остальных снимает enabled.
    private void SwitchTo(Camera on, Camera off)
    {
        if (on == null || off == null) return;
        on.enabled = true;
        off.enabled = false;
    }
}