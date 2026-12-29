# Сцена «После удара» для съёмки в облаке

90 кадров: `02700.jpg`–`02789.jpg`, 356 на 633. Код в `Код/komar`, модели в `Модели`.

    pip install bpy==5.2.3        # нужен Python 3.13
    cd "Код/komar"
    python kadry.py -- vozduh ../../kadry 33 0 89 1

Числа: процент размера, первый кадр, последний, шаг. Уже снятые кадры пропускаются. Без видеокарты считает процессор.
Для сравнения в `obrazec` лежат кадры 02706, 02736 и 02766, снятые на компьютере автора.

## Чужие модели и лицензии

- Голова: Lee Perry-Smith, https://www.triplegangers.com, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), изменена.
- Кисти рук: "hand", kevinruiz, https://sketchfab.com/3d-models/hand-a43c9c9059b24e2aa4af08d1a76f0916, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), изменены.
- Тело: MakeHuman / MPFB, CC0. Комната и ткани: Poly Haven, CC0.
