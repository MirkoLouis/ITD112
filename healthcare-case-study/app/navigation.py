"""The dashboard's page list, grouped into sidebar sections. Home.py builds
st.navigation from it, and the tests check that every page file is
listed exactly once."""

# Section -> pages as (file under app/, sidebar title, Material icon)
SECTIONS = {
    "Overview": [
        ("pages/0_Overview.py", "Overview", ":material/home:"),
    ],
    "Data": [
        ("pages/1_Dataset.py", "Dataset", ":material/table_chart:"),
        ("pages/2_Preparation.py", "Preparation", ":material/cleaning_services:"),
        ("pages/3_EDA.py", "Exploratory Data Analysis", ":material/query_stats:"),
    ],
    "Charts: R vs Python": [
        ("pages/4_Scatterplot.py", "Scatterplot", ":material/scatter_plot:"),
        ("pages/5_Line_Plot.py", "Line Plot", ":material/show_chart:"),
        ("pages/6_Heatmap.py", "Heatmap", ":material/grid_on:"),
        ("pages/7_Cluster_Map.py", "Cluster Map", ":material/account_tree:"),
        ("pages/8_R_vs_Python.py", "R vs Python", ":material/compare_arrows:"),
    ],
    "Model (ITD105)": [
        ("pages/9_Predictive_Model.py", "Predictive Model", ":material/model_training:"),
    ],
    "Conclusions": [
        ("pages/10_Findings.py", "Findings", ":material/lightbulb:"),
        ("pages/11_References.py", "References", ":material/menu_book:"),
    ],
}


def page_entries() -> list[tuple[str, str, str, str]]:
    """Every page as (section, file, title, icon), in sidebar order."""
    return [(section, *page) for section, pages in SECTIONS.items() for page in pages]


def page_title(file: str) -> str:
    """The sidebar title of a listed page file (KeyError if not listed)."""
    return {page_file: title for _, page_file, title, _ in page_entries()}[file]
