### Results

- **Every model more than halves the baseline's error.** The random forest predicts life expectancy for economies it never saw with a mean absolute error of 2.59 years (R² 0.82), against 7.06 years for always predicting the average. Gradient boosting (2.81) and Ridge regression (2.95) follow.
- **On the 2018 to 2023 holdout** the random forest's error is lower, 2.04 years (R² 0.86). That test predicts later years of economies the model already saw, while the group folds predict economies it never saw.

### What drives the predictions

- **The top 4 features by mean absolute SHAP value** are basic sanitation (1.93 years), basic drinking water (1.63), GDP per capita (1.30) and health spending per capita (1.09).
- **The ranking is stable.** Permutation importance, measured on economies each fold's model never saw, ranks all 8 features in the same order.
- **Two features contribute least:** the out-of-pocket share (0.44) and health spending as a share of GDP (0.42).

### The Philippines, 2023

- **Predicted 70.64 years, actual 69.83.** The model starts from its average prediction of 70.87 years and adds each feature's contribution. This prediction is in-sample: the explained model was trained on all rows, this one included; the out-of-sample errors are the ones in the table above.
- **The 5 largest contributions by absolute value:**
  - basic sanitation (86% of people) adds 1.08 years;
  - GDP per capita subtracts 0.91;
  - basic drinking water (95%) adds 0.77;
  - the missing physicians figure subtracts 0.54;
  - health spending per capita subtracts 0.26.

### Caveats

- **Association, not causation.** SHAP explains what the model relies on, not what would raise life expectancy. GDP per capita moves closely with health spending per capita (Spearman 0.94 on the rows where both are present), so their contributions overlap and neither can be read on its own.
- **Correlated rows.** The up to 24 years of one economy are not independent observations; grouping the folds by economy keeps them out of each other's tests but does not make them independent.
- **COVID-19** may distort 2020 and 2021. Missing values (physicians most of all, 44.6% of rows) are treated by the model as information, not filled in.
