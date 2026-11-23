# DeorbitCalc
 
**Open-source Monte Carlo simulation tool for satellite deorbit compliance**
 
DeorbitCalc models satellite orbital decay under uncertainty to help satellite operators assess whether their spacecraft will meet the FCC's 5-year post-mission deorbit rule. It quantifies the probability of compliance across a range of atmospheric, solar, and ballistic coefficient uncertainties.
 
🔗 **Live App:** [deorbitcalc.streamlit.app](https://deorbitcalc.streamlit.app)
 
---
 
## Why This Exists
 
The FCC now requires all low-Earth orbit satellites to deorbit within 5 years of mission end. But orbital decay is inherently uncertain — it depends on solar activity, atmospheric density, satellite cross-section, and drag characteristics that are difficult to predict precisely. A single-point estimate of decay time is not enough. Operators need to understand the probability distribution of deorbit time to make informed compliance decisions.
 
DeorbitCalc was built to fill that gap. It grew out of a capstone project at the Yale Young Global Scholars program on eliminating space debris using drag sails, and was developed further after conversations with researchers in the space sustainability community.
 
## What It Does
 
DeorbitCalc includes seven deployed modules:
 
### 1. Atmospheric Modeling (`atmosphere.py`)
Models atmospheric density as a function of altitude, incorporating solar flux (F10.7) variability and geomagnetic activity. Supports uncertainty ranges across atmospheric parameters.
 
### 2. Orbital Decay Simulation (`decay.py`)
Propagates satellite orbits forward in time using simplified general perturbation models with atmospheric drag. Tracks altitude over time until reentry.
 
### 3. Monte Carlo Simulation (`montecarlo.py`)
Runs thousands of decay simulations with randomized input parameters drawn from user-specified uncertainty distributions. Produces probability distributions of deorbit time and compliance likelihood.
 
### 4. Sensitivity Analysis (`sensitivity.py`)
Identifies which input parameters (altitude, mass, drag coefficient, solar flux, etc.) have the greatest impact on deorbit time uncertainty. Helps operators focus mitigation efforts where they matter most.
 
### 5. Bayesian Inference (`bayesian.py`)
Updates decay predictions as new tracking data becomes available. Uses prior distributions on uncertain parameters and updates them with observed orbital data to produce posterior estimates of deorbit time.
 
### 6. Knowledge Graph (`knowledge_graph.py`)
Maps relationships between deorbit variables — how atmospheric conditions, satellite properties, and orbital parameters interact and influence compliance outcomes.
 
### 7. Interactive App (`app.py`)
A Streamlit web application with tabs for each module, allowing users to configure parameters, run simulations, and visualize results interactively.
 
### Coming Soon: Decision Intelligence (`decision.py`)
A decision intelligence module that uses binary search to find the minimum drag sail area needed to meet FCC 5-year deorbit compliance at a user-specified confidence level. Currently in development.
 
## Built With
 
- **Python** — core simulation engine
- **NumPy / SciPy** — numerical computation and statistical distributions
- **Streamlit** — interactive web application
- **Matplotlib / Plotly** — data visualization
- **NetworkX** — knowledge graph construction
## Getting Started
 
### Run Locally
 
```bash
git clone https://github.com/SSRFTX/deorbitcalc.git
cd deorbitcalc
pip install -r requirements.txt
streamlit run app.py
```
 
### Use the Live App
 
Visit [deorbitcalc.streamlit.app](https://deorbitcalc.streamlit.app) — no installation required.
 
## Background
 
This project applies concepts from:
 
- **Uncertainty Quantification** — propagating parameter uncertainty through simulation
- **Bayesian Inference** — updating predictions with observed data
- **Probability Theory** — modeling stochastic atmospheric and orbital processes
- **Sensitivity Analysis** — identifying key drivers of outcome variance
- **Knowledge Graphs** — mapping variable relationships in complex systems
## About the Author
 
Built by a high school student in Texas, with an interest in applied mathematics, computational engineering, and space sustainability.
 

## License
 
MIT License — see [LICENSE](LICENSE) for details.
 
## Contributing
 
Issues, feature requests, and pull requests are welcome. If you are a researcher or satellite operator interested in collaborating, please open an issue or reach out.
 
