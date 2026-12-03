### Variables

The input is 17 economies by 13 indicators, each economy's latest value from 2019 to 2023.
- Each indicator is a z-score across the economies, with health spending and GDP per capita in log10.
- Hong Kong SAR and North Korea are left out because they lack data.
- Rows and columns are both clustered, with Euclidean distance and Ward linkage.
- The economy tree is cut into four groups, numbered by mean GDP per capita, highest first.

### Groups

| Group | Economies | Profile (mean z-scores) |
|---|---|---|
| 1 | Australia, Japan, Korea, New Zealand, Singapore | Highest life expectancy (1.28) and health spending (1.28); lowest mortality, for example NCD mortality −1.26 |
| 2 | China, Malaysia, Mongolia, Thailand | Near the average on most indicators; below-average child and maternal mortality (−0.54, −0.60); above-average DPT3 coverage (0.62) and physicians (0.52) |
| 3 | Cambodia, Indonesia, Lao PDR, Myanmar, **Philippines**, Timor-Leste, Viet Nam | Above-average mortality (under-5 0.76, maternal 0.78, NCD 0.68, TB 0.56); below-average spending (−0.78) and physicians (−0.80); higher out-of-pocket share (0.59) |
| 4 | Papua New Guinea | Far below everyone on basic water (−3.31), sanitation (−3.27) and DPT3 coverage (−3.05) |

The indicator tree has two main branches:
- the mortality indicators and TB incidence, with the out-of-pocket share joining this branch last, at its highest merge;
- the resource and coverage indicators (spending, physicians, immunization, water and sanitation) with life expectancy and GDP.

### Findings

- **The Philippines belongs to Group 3**, with Cambodia, Indonesia, Lao PDR, Myanmar, Timor-Leste and Viet Nam. This answers research question 4.
- **Within Group 3, the Philippines stands out on two diseases.** Its TB incidence (z 1.75) and NCD mortality (1.70) are more than one standard deviation above the group's mean.
- **It does better than its group on basic services and maternal mortality.** Its DPT3 coverage (+0.65) and basic water access (+0.47) are above the group's mean, and its maternal mortality is below it (−0.62).
- **Caution:** the groups depend on the indicators chosen and on the number of groups. They describe similarity in this data, not a fixed classification.
