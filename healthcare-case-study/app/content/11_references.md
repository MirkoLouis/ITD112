### References

Studies cited on these pages, APA 7th edition. Each is from 2022 or later and free to read.

Anwar, A., Hyder, S., Mohamed Nor, N., & Younis, M. (2023). Government health expenditures and health outcome nexus: A study on OECD countries. *Frontiers in Public Health, 11*, 1123759. https://doi.org/10.3389/fpubh.2023.1123759

Arun, G., George, A. B., & Arif, M. (2026). Explainable machine learning analysis of medicine pricing and life expectancy across countries. *Discover Health Systems, 5*(1), 57. https://doi.org/10.1007/s44250-026-00360-9

Bifarin, O. O. (2023). Interpretable machine learning with tree-based Shapley additive explanations: Application to metabolomics datasets for binary classification. *PLOS ONE, 18*(5), e0284315. https://doi.org/10.1371/journal.pone.0284315

Haw, N. J. L. (2023). Inequalities and impacts on poverty incidence of tobacco, alcohol, and health out-of-pocket expenditures in the Philippines, 2012–2018. *Social Sciences & Humanities Open, 8*(1), 100595. https://doi.org/10.1016/j.ssaho.2023.100595

Lipesa, B. A., Okango, E., Omolo, B. O., & Omondi, E. O. (2023). An application of a supervised machine learning model for predicting life expectancy. *SN Applied Sciences, 5*(7), 189. https://doi.org/10.1007/s42452-023-05404-w

Mathrani, A., Wang, J., Li, D., & Zhang, X. (2023). Clustering analysis on Sustainable Development Goal indicators for forty-five Asian countries. *Sci, 5*(2), 14. https://doi.org/10.3390/sci5020014

Polcyn, J., Voumik, L. C., Ridwan, M., Ray, S., & Vovk, V. (2023). Evaluating the influences of health expenditure, energy consumption, and environmental pollution on life expectancy in Asia. *International Journal of Environmental Research and Public Health, 20*(5), 4000. https://doi.org/10.3390/ijerph20054000

Purssell, E., Frood, S., & Sagoo, R. (2025). Beyond the labels: Classifying countries by child health outcomes – A cluster analysis of child mortality and child-health data. *Global Health Action, 18*(1), 2526315. https://doi.org/10.1080/16549716.2025.2526315

Zhang, H., Qiao, H., Li, X., Uddin, I., Li, R., & Zhang, X. (2025). Determinants of life expectancy in high longevity countries: Evidence from machine learning. *Frontiers in Public Health, 13*, 1687871. https://doi.org/10.3389/fpubh.2025.1687871

### Data source

| Source | Licence | Access | Used for |
|---|---|---|---|
| World Bank. (n.d.). *World development indicators* [Data set]. Retrieved December 3, 2026, from https://databank.worldbank.org/source/world-development-indicators | CC BY 4.0 | World Bank API (wbgapi; WDI R package) | Every chart, table and the model; frozen snapshot of 2026-12-03 |

### Software used

Tools, not cited studies; versions as installed for this project.

| Tool | Version | Used for |
|---|---|---|
| R | 4.5.2 | R charts and cleaning |
| ggplot2 | 4.0.4 | Scatterplot, line plot, heatmap (R) |
| pheatmap | 1.0.13 | Cluster map (R) |
| dplyr, readr, tidyr | 1.2.1, 2.2.0, 1.3.2 | R data handling |
| WDI (R) | 2.8.0 | Second download in R, to confirm the snapshot |
| yaml, gtable (R) | 2.3.12, 0.3.6 | Reading the config; cluster map layout |
| Python | 3.14.4 | Python charts, cleaning, model, dashboard |
| pandas, numpy, scipy | 3.1.1, 2.5.5, 1.18.1 | Python data handling and statistics |
| matplotlib, seaborn | 3.11.2, 0.13.2 | Python charts |
| scikit-learn | 1.9.1 | Models and cross-validation |
| shap | 0.54.1 | Model explanation |
| wbgapi | 1.0.14 | World Bank API download |
| Streamlit, Pillow, PyYAML | 1.67.0, 13.0.0, 6.0.4 | This dashboard |
