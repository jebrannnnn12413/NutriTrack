# Indian dish recognition

Select **Scan a plate → Indian dishes · single food** in the full installation. The classifier ranks 15 possible names for one photo. It leaves the match blank for you to confirm against your own food library. Some labels have no direct equivalent in a new account. Add your own food or recipe when needed. Portion size, oil and calorie totals cannot be determined from the photo.

## Evaluation on 105 test images

Each class contributed 16 training images and seven held-out test images. The first choice matched the dataset label on 67 of 105 photos (63.8%). The correct label was in the first three on 97 of 105 (92.4%). These two scores include images where the app would withhold suggestions.

The app shows suggestions only when the largest raw score is at least 1.8 and its lead over the second score is at least 0.55. This rule displayed suggestions on 64 photos (61.0% coverage). The first suggestion was right on 52 of those (81.25%). It was wrong on 12. The other 41 photos required manual identification.

| Dish | First of 7 | Top three of 7 | Shown | Correct first when shown |
| --- | ---: | ---: | ---: | ---: |
| Biryani | 6 | 7 | 5 | 5 |
| Chole bhature | 4 | 6 | 1 | 1 |
| Dabeli | 5 | 7 | 5 | 5 |
| Dal | 3 | 5 | 5 | 3 |
| Dhokla | 4 | 6 | 4 | 3 |
| Dosa | 3 | 7 | 6 | 3 |
| Jalebi | 6 | 7 | 6 | 6 |
| Kathi roll | 6 | 7 | 5 | 5 |
| Kofta | 2 | 6 | 2 | 1 |
| Naan | 6 | 7 | 6 | 6 |
| Pakora | 4 | 7 | 4 | 3 |
| Paneer | 5 | 7 | 3 | 3 |
| Pani puri | 4 | 5 | 4 | 4 |
| Pav bhaji | 3 | 6 | 5 | 1 |
| Vada pav | 6 | 7 | 3 | 3 |

The score is an uncalibrated classifier output. The decision rule is a heuristic. The sample is small and comes from the same dataset as training. There is no independent evaluation of unrelated images, multi-dish plates, near-duplicates, different cameras or foods outside the 15 categories. A recognisable image of another meal can still receive a wrong suggestion. No photo creates a diary entry automatically.

## Reproducing the fit

The sample comes from [Indian Foods Dataset](https://huggingface.co/datasets/bharat-raghunathan/indian-foods-dataset) by bharat-raghunathan, marked CC0-1.0, revision `ef509a8b4bfd46b76530ad329f81586faf904aad`. The source photos are excluded from this repository. The tables below refer to zero-based dataset viewer row indices in the named splits. The sample used the viewer JPEGs. Original parquet bytes or different resizes can change the embeddings.

Save each listed image as `samples/<split>/<class id>/<row index>.jpg`. Install requirements-vision.txt in the project environment. Run the following from the project root in a working copy. It replaces data/indian.json.

~~~sh
python scripts/train_indian.py --train samples/train --test samples/test --size 16 --eval-size 7
~~~

The script selects filenames in lexicographic order and checks for identical bytes between splits. The frozen [Food-101 ViT](https://huggingface.co/nateraw/vit-base-food101) processes 112 × 112 RGB images with interpolated positional embeddings. The first token is a 768-dimensional feature vector. After normalising its length, the script fits multinomial logistic regression with C = 12. It stores the coefficients, bias, labels and report as JSON. Training used Python 3.12, torch 2.8 CPU, Transformers 4.57.6, scikit-learn 1.10, NumPy 2.5.5 and Pillow 13. Run the full launcher to fetch the frozen model on first use or point FOOD_MODEL_PATH at a compatible local copy.

<details>
<summary>Training and test row indices</summary>

| Class ID | Train | Test |
| --- | --- | --- |
| 0 | 0, 1, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 2, 20, 21, 22 | 0, 1, 2, 3, 4, 5, 6 |
| 1 | 183, 184, 185, 186, 187, 188, 189, 190, 191, 192, 193, 194, 195, 196, 197, 198 | 46, 47, 48, 49, 50, 51, 52 |
| 2 | 443, 444, 445, 446, 447, 448, 449, 450, 451, 452, 453, 454, 455, 456, 457, 458 | 112, 113, 114, 115, 116, 117, 118 |
| 3 | 619, 620, 621, 622, 623, 624, 625, 626, 627, 628, 629, 630, 631, 632, 633, 634 | 156, 157, 158, 159, 160, 161, 162 |
| 4 | 827, 828, 829, 830, 831, 832, 833, 834, 835, 836, 837, 838, 839, 840, 841, 842 | 209, 210, 211, 212, 213, 214, 215 |
| 5 | 1025, 1026, 1027, 1028, 1029, 1030, 1031, 1032, 1033, 1034, 1035, 1036, 1037, 1038, 1039, 1040 | 259, 260, 261, 262, 263, 264, 265 |
| 6 | 1161, 1162, 1163, 1164, 1165, 1166, 1167, 1168, 1169, 1170, 1171, 1172, 1173, 1174, 1175, 1176 | 293, 294, 295, 296, 297, 298, 299 |
| 7 | 1405, 1406, 1407, 1408, 1409, 1410, 1411, 1412, 1413, 1414, 1415, 1416, 1417, 1418, 1419, 1420 | 355, 356, 357, 358, 359, 360, 361 |
| 8 | 1677, 1678, 1679, 1680, 1681, 1682, 1683, 1684, 1685, 1686, 1687, 1688, 1689, 1690, 1691, 1692 | 423, 424, 425, 426, 427, 428, 429 |
| 9 | 2210, 2211, 2212, 2213, 2214, 2215, 2216, 2217, 2218, 2219, 2220, 2221, 2222, 2223, 2224, 2225 | 557, 558, 559, 560, 561, 562, 563 |
| 10 | 2492, 2493, 2494, 2495, 2496, 2497, 2498, 2499, 2500, 2501, 2502, 2503, 2504, 2505, 2506, 2507 | 628, 629, 630, 631, 632, 633, 634 |
| 11 | 2793, 2794, 2795, 2796, 2797, 2798, 2799, 2800, 2801, 2802, 2803, 2804, 2805, 2806, 2807, 2808 | 704, 705, 706, 707, 708, 709, 710 |
| 12 | 3000, 3001, 3002, 3003, 3004, 3005, 3006, 3007, 3008, 3009, 3010, 3011, 3012, 3013, 3014, 3015 | 756, 757, 758, 759, 760, 761, 762 |
| 13 | 3141, 3142, 3143, 3144, 3145, 3146, 3147, 3148, 3149, 3150, 3151, 3152, 3153, 3154, 3155, 3156 | 792, 793, 794, 795, 796, 797, 798 |
| 14 | 3381, 3382, 3383, 3384, 3385, 3386, 3387, 3388, 3389, 3390, 3391, 3392, 3393, 3394, 3395, 3396 | 853, 854, 855, 856, 857, 858, 859 |

</details>
