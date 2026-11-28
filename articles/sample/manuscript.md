# Moisture sorption of a model starch powder described by the GAB equation (synthetic test manuscript)

## Abstract

This synthetic manuscript tests the JVAR AI first-pass review. We fit the GAB equation to six equilibrium moisture points of a model starch powder at 25 °C. The fitted monolayer moisture content is 0.077 g/g dry basis. The fit is a description of the given data only; no measurements were made for this paper.

Keywords: sorption isotherm; GAB model; starch; test

## Introduction

Sorption isotherms of food powders are commonly described by the GAB model (Timmermann 2003). We ask how well the three-parameter GAB equation describes a small illustrative data set; parameter uncertainty is outside the scope of this test.

## Methods

The GAB equation is X = Xm·C·K·aw / ((1 − K·aw)(1 − K·aw + C·K·aw)), where X is the equilibrium moisture content (g/g dry basis), aw is water activity, Xm the monolayer moisture content, and C and K are constants. Six points were used: aw = 0.11, 0.23, 0.33, 0.43, 0.53, 0.75 with X = 0.052, 0.074, 0.088, 0.101, 0.116, 0.165 g/g. Parameters were fitted by nonlinear least squares in a spreadsheet (attached). The language model Claude (Anthropic, claude-opus-5-5) was used to check the spreadsheet formulas and to edit the English; the author re-derived the equation, checked every number, and is responsible for the content.

## Results

The fit gave Xm = 0.077 g/g, C = 18.9 and K = 0.736 (R² = 0.9998, root-mean-square error 0.0004 g/g). The largest residual is 0.0007 g/g, and the residuals show no trend with aw. Parameter uncertainties were not estimated.

## Discussion

The GAB model describes these six points well within 0.11 ≤ aw ≤ 0.75. With only six points the constants C and K are correlated, and the fit says nothing about behaviour above aw = 0.75. Measured isotherms at several temperatures would be needed to estimate sorption enthalpy.

## Conclusions

Within the range of the data, the GAB equation describes the sorption of this model powder with Xm = 0.077 g/g. The result is descriptive and is not validated against new measurements.

## Data availability

The spreadsheet with the data and the fit is attached as supplementary material.

## Competing interests

None.

## Funding

None.

## References

Timmermann EO (2003) Multilayer sorption parameters: BET or GAB values? Colloids Surf A 220:235–260. https://doi.org/10.1016/S0927-7757(03)00059-1
