# Pleural fit on both sides

Run `node scripts/measure-pleural-fit.mjs` from the repository root. The script assembles the shipped male reference, including phrenic overlays. It identifies the largest closed positive-x component of `ZA:pleura`, verifies that its welded edges each have two faces, and measures each left lung and left visceral pleura vertex to its nearest triangle. Coordinates are converted from atlas metres to millimetres. A generalized winding number with absolute value over 0.5 classifies a vertex as inside; positive signed distances are outside. A 2 mm synthetic cube tests an interior distance of −1 mm and an exterior distance of +2 mm. The selected shell has 678 triangles and a signed volume of approximately 1.498 L.

## Axial sections

![Cross sections of the two fitted pleural surfaces at four atlas heights](review-plates/pleural-sections.svg)

Run `node scripts/render-pleural-sections.mjs` to regenerate the plate from the assembled triangles. Each plane cuts both surfaces at the same atlas height. R and L denote the patient's sides. The blue-green line follows the selected parietal shell and the rust line follows the fitted visceral surface. The plots show registration differences between donors. The gap between lines cannot establish a physiological distance.

Source geometry and adaptations are credited in [Attribution](../public/ATTRIBUTION.md). The plate is available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Regression checks

`node scripts/validate-thorax-fit.mjs` also fails when a lung is creased or when 8% or more of the rib and costal cartilage vertices on its side lie inside it. The share is 4.7% on the left and 5.9% on the right. It was about a quarter on the right before the smooth fit.

`npm test` runs `node scripts/measure-pleural-fit.mjs --check` on the left and repeats it with `--right`. The checks flag increased exterior counts and maxima above the rounded baseline plus 0.01 mm. This allowance covers rounding. If sampling changes, review the new surface and sample counts before setting a new baseline. The checks do not detect every local displacement or test triangle intersections.

## Effect of the phrenic fit

Run the command above with `--right` for the largest closed negative-x shell. Repeat either side with `--without-phrenic` to omit both replacement buffers described in [Attribution](../public/ATTRIBUTION.md). The counts below compare the same mesh IDs with the same vertex counts. The buffers move both the reference shell and the surfaces being measured.

| Surface | Exterior vertices before overlays | Exterior vertices with overlays | Maximum in both fits (mm) |
| --- | ---: | ---: | ---: |
| Left lung | 1,247 / 4,865 | 697 / 4,865 | 26.68 before, 11.14 after |
| Left visceral pleura | 1,398 / 3,002 | 1,047 / 3,002 | 28.16 before, 11.97 after |
| Right lung | 1,951 / 5,740 | 1,119 / 5,740 | 19.14 before, 9.84 after |
| Right visceral pleura | 1,829 / 3,002 | 1,278 / 3,002 | 20.03 before, 9.80 after |

The overlay now holds a new smooth fit of the donor lung on both sides, described in [Attribution](../public/ATTRIBUTION.md#fitted-organ-surfaces), so counts and distances fall. In the earlier fit, the [importer](../scripts/import-male-thorax-gaps.py) pulls a crossing visceral vertex inward only when the nearest sampled lung vertex lies inside the parietal surface. It preserves lung tissue extending beyond the donor shell. Removing the overlays would lose the phrenic clearance adjustment and leave the underlying registration problem.

## Left side with overlays

The anterior comparison uses the historical subset of meshes `FIT:lung-01` through `FIT:lung-04`. It does not cover the entire upper lobe.

| Surface or region | Outside / sampled vertices | Exterior distance p50 / p90 / p99 / max (mm) |
| --- | ---: | ---: |
| All left lung meshes | 697 / 4,865 | 1.74 / 5.50 / 10.39 / 11.14 |
| Upper lung anterior, y > 1300 and z > 0 mm | 166 / 438 | 1.57 / 5.20 / 6.50 / 7.02 |
| Left visceral pleura | 1,047 / 3,002 | 1.59 / 5.31 / 10.15 / 11.97 |
| Left posterior basal segment | 122 / 431 | 1.97 / 3.64 / 5.04 / 5.80 |
| Left medial basal segment | 37 / 281 | 2.20 / 3.33 / 3.69 / 3.82 |

Percentiles cover exterior vertices only, using the lower indexed observation; they are not area-weighted. Counts include repeated vertices at mesh seams and the separate hilar meshes. The largest left-lung distance occurs at approximately (89.68, 1220.63, 59.36) mm and the largest visceral-pleura distance at (89.76, 1221.81, 56.89) mm. The script prints the per-mesh distribution and maxima. It samples vertices, so triangle interiors can protrude farther.

The [older review packet](thorax-review-packet.md) describes the earlier left fit, so its figures do not apply to this surface. The registered surfaces are different donors, and the fitted surfaces are unsuitable for volumetry or surgical planning.

## Scratch correction trial

This trial used the earlier left fit, before the smooth version replaced it. A scratch-only smooth displacement pulled lung and visceral-pleura vertices in the negative z direction, with a maximum of 3 mm at (90.76, 1366.49, 22.27) mm and Gaussian width 25 mm. In the resulting fixture the measured anterior maximum fell from 8.12 to 6.44 mm, but the region had 513 sampled vertices rather than 516 because the region filter is applied after displacement. No triangle normal flipped in the trial; that alone does not establish topology or collision safety. The focused airway check found medial basal agreement fell from 102/141 to 101/141 (72.34% to 71.63%), exceeding its 0.5 percentage-point tolerance, so the trial was rejected. Whole-lung basal airway containment was unchanged. Clearance and surface-intersection checks were not performed; no safety conclusion follows from this trial.

For independent scratch geometry, `--fixture /path/to/file.json` accepts the same in-memory part overrides as `validate-lung-registration.mjs`: part IDs mapped to flat `pos` arrays in metres and flat triangle-index `idx` arrays. It writes no model files. These measurements establish geometric discrepancies, not anatomical ground truth or a clinically validated correction.
