# Картинки Афанасия для заставки (Nano Banana)

Делает Роман, вырезает и вставляет координатор. Нужны три картинки, все в одном
чате и по порядку: вторая и третья — правки первой, иначе у Афанасия поплывут
размер и поза, и в заставке он будет дёргаться при смене картинки.

Образец — `output/zastavka/afanasy_obrazec.png` (вырезан из ролика, мягкий).
Готовое — в `output/zastavka/art/`: `afanasy_1.png`, `afanasy_2.png`,
`afanasy_3.png`. Обе папки в git не идут.

Размер — квадрат 2K или больше: на экране 4K Афанасий высотой до 1400 точек.
Фон — ровный зелёный, а не «прозрачный»: вместо прозрачности нейросеть рисует
клетку. Зелёного в самом Афанасии нет, поэтому он вырезается чисто.

## 1. Основная: радостный

К запросу приложить образец.

```text
Redraw this exact character as a clean, sharp, high-resolution illustration. Keep the design identical: round fluffy blue body, purple swept hair tuft, two pink-lilac horns, big round eyes with dark purple pupils and white highlights, small nose, smile with a pink tongue and little teeth, purple arms and feet. Keep the same pose, proportions, colors and front view as in the reference. Crisp fur edges, smooth shading, no blur, no outline.
Full body, centered, nothing cropped, wide empty margin on every side.
Background: one flat solid pure green color #00FF00 with no gradient. No shadow, no ground, no glow, no green light on the fur, no text.
Square image, 1:1, 2K resolution.
```

## 2. С закрытыми глазами

В том же чате, следом за удачной первой.

```text
Edit the last image. Change only the eyes: both eyes are gently closed, with light blue fluffy eyelids and a soft curved dark purple line, a happy blink. Everything else must stay exactly the same: position, size, pose, fur, horns, hair, mouth, colors, and the flat #00FF00 background.
```

## 3. В прыжке: удивлённый

В том же чате; первую картинку приложить ещё раз, чтобы правилась она, а не вторая.

```text
Edit this image. The same character is now jumping out of water, surprised and delighted: eyes open wide, mouth open in a big excited smile, both arms raised up to the sides, feet hanging down. Keep the head, horns, hair, body size, position in the frame, colors and drawing style exactly the same. No water, no splashes, no motion lines. Same flat solid #00FF00 background, full body, nothing cropped, wide margin on every side.
```

## Как понять, что картинка годится

- рога, чёлка и зубы как на образце, пальцы и лапы не лишние;
- Афанасий целиком в кадре, до краёв есть запас;
- фон одного цвета, без тени под лапами;
- на второй картинке изменились только глаза.

Не вышло — просить переделать тем же запросом, лучше в новом чате с образцом.
Скачивать файл в полном размере, а не снимком экрана.
