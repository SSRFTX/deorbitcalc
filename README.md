# DeorbitCalc
 
**An open-source tool that estimates whether a satellite will deorbit in time, and how sure we can be.**
 
DeorbitCalc simulates how a satellite's orbit decays under atmospheric drag. Instead of giving one answer, it shows a range of outcomes and the chance of meeting the FCC's 5-year deorbit rule.
 
**Live app:** [deorbitcalc.streamlit.app](https://deorbitcalc.streamlit.app)
 
## Why this exists
 
The FCC's 5-year rule covers the satellites it authorizes that end their missions in low Earth orbit. They must deorbit as soon as practicable, and no later than 5 years after the mission ends.
 
Orbital decay is hard to predict. It depends on solar activity, air density, and the satellite's shape and mass. A single estimate hides that uncertainty, so DeorbitCalc reports how likely compliance is.
 
The project grew out of a Yale Young Global Scholars capstone on using drag sails to reduce space debris.
 
## What each tab does
 
| Tab | Question it answers |
| --- | --- |
| **Single Decay** | How long until re-entry if every input is exactly right? |
| **Monte Carlo** | If the inputs are uncertain, what is the chance of re-entry within 5 years? |
| **Sensitivity** | Which uncertain input affects the result most? |
| **Bayesian Update** | How does the prediction change once we observe the real decay rate? |
| **Knowledge Graph** | How are example satellites, operators, orbits and regulators connected? |
| **Decision Intelligence** | What is the smallest drag sail that meets the rule at a chosen confidence level? |
| **Possibilistic Analysis** | What can we say about compliance without assuming exact probabilities? |
 
The sidebar settings apply to the first four tabs, except that Sensitivity uses its own drag coefficient range. Decision Intelligence and Possibilistic Analysis have their own inputs.
 
### Example
 
For a 150 kg satellite at 500 km with a drag coefficient of 2.2:
 
- The smallest sail that gives at least 95% compliance within 5 years is about **1.8 m²**.
- With a 2 m² sail, the probability model gives **98.2%** compliance.
- For the same 2 m² sail, possibility theory gives a possibility of **1.00** but a necessity of only **0.23**. Compliance is fully plausible, but the evidence does not guarantee it.
 
These numbers use the fixed atmosphere table described below.
 
## How well does it work?
 
I compared the model with 20 small satellites that really re-entered. They all started near 400 km.
 
| | Fixed atmosphere table | Real solar activity (NRLMSIS 2.1) |
| --- | --- | --- |
| Typical size of error | 2.22x | **1.35x** |
| Inside the Monte Carlo 5% to 95% range | 5 of 20 | **17 of 20** |
| Inside the widest possibility range | 20 of 20 | 20 of 20 |
| Predicted / actual, quiet Sun | 0.44 | 0.92 |
| Predicted / actual, active Sun | 2.17 | 0.90 |
 
A 1.35x error means a typical prediction is about 1.35 times too long or too short. A predicted / actual value of 1.00 would be perfect.
 
The fixed table predicts re-entry too early when the Sun is quiet and too late when it is active. Using real solar activity removes most of that error.
 
The satellites were chosen from Jonathan McDowell's GCAT catalog using fixed rules and a random seed. Some were then removed, mostly because they had fold-out panels or sails that make their drag area uncertain. `excluded.csv` lists each one and the reason.
 
## Limitations
 
- **The web app uses the fixed atmosphere table.** The solar activity model currently runs only in the validation script.
- **The solar results use solar activity that was already measured.** Predicting a future re-entry also depends on a solar forecast, so errors would be larger.
- **Validation covers small satellites near 400 km only.** Larger satellites, higher orbits and drag sails have not been tested against real data.
- **Orbits are assumed to be circular**, and drag is the only force that changes them.
- **Lifetimes are capped at 30 years.**
- **The knowledge graph is a small, hand-built example**, not a regulatory database.
 
This is a learning and research project. It should not be used for a regulatory filing.
 
## Run it yourself
 
You need Python 3 and Git.
 
```bash
git clone https://github.com/SSRFTX/deorbitcalc.git
cd deorbitcalc
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
 
To reproduce the validation results:
 
```bash
python validate.py
python validate.py --solar
```
 
## Project files
 
| File | Purpose |
| --- | --- |
| `app.py` | Streamlit web app |
| `atmosphere.py` | Air density: fixed table, and NRLMSIS 2.1 with solar activity |
| `decay.py` | Orbital decay simulation |
| `montecarlo.py` | Monte Carlo simulation |
| `sensitivity.py` | Sobol sensitivity analysis |
| `bayesian.py` | Bayesian updating |
| `knowledge_graph.py` | Satellite and regulation graph |
| `decision.py` | Minimum sail area search |
| `possibility.py` | Possibility and necessity of compliance |
| `validate.py` | Comparison with real re-entries |
| `pick_satellites.py` | Selects validation satellites from GCAT |
| `satellites.csv`, `excluded.csv` | Satellites used for validation, and those removed |
| `solar_activity.csv` | Measured and predicted solar activity |
 
**Built with:** Python, NumPy, SciPy, Streamlit, Matplotlib, SALib, NetworkX and pymsis.
 
## Data sources
 
- Satellite data: [GCAT](https://planet4589.org/space/gcat), J. McDowell, CC-BY. The CURTIS satellite uses data from a Kyutech annual report.
- Solar activity: [CelesTrak](https://celestrak.org/SpaceData/)
- Atmosphere model: NRLMSIS 2.1, through [pymsis](https://github.com/SWxTREC/pymsis)
 
## About the author
 
Built by a high school student in Texas interested in applied mathematics, computing and space sustainability.
 
## Contributing
 
Issues, suggestions and pull requests are welcome. If you are a researcher or satellite operator and want to collaborate, please open an issue.
 
## License
 
MIT License. See [LICENSE](LICENSE).
 