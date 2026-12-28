from datetime import date
import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from decay import simulate_decay, solar_lifetimes
from atmosphere import load_solar_activity
from montecarlo import run_monte_carlo
from sensitivity import run_sensitivity
from bayesian import bayesian_update
from knowledge_graph import build_graph, query_by_regulator
from decision import find_minimum_sail_area, sail_area_sweep, _draw_samples
from possibility import possibilistic_compliance

st.set_page_config(page_title="DeorbitCalc", layout="wide")
st.title("DeorbitCalc")
st.markdown("**Decision support for satellite deorbit planning**")
st.markdown(
    "Will a satellite come down within the FCC's 5-year limit, how sure can we be, "
    "and how big a drag sail does it need? DeorbitCalc combines orbital decay physics, "
    "solar activity and several ways of measuring uncertainty to help answer those questions."
)
st.caption(
    "Open source. The solar activity model was tested against 20 real satellites that have re-entered."
)
st.sidebar.header("Satellite Parameters")
altitude = st.sidebar.slider("Initial Altitude (km)", 200, 800, 500, step=10)
mass = st.sidebar.number_input("Satellite Mass (kg)", 1.0, 10000.0, 150.0, step=10.0)
area = st.sidebar.number_input("Drag Sail Area (m²)", 0.1, 100.0, 10.0, step=0.5)
Cd_mean = st.sidebar.slider("Drag Coefficient (Cd)", 1.0, 4.0, 2.2, step=0.1)
n_runs = st.sidebar.selectbox("Monte Carlo Runs", [100, 500, 1000, 2000], index=1)
start_date = st.sidebar.date_input("Date it starts falling", date.today(), min_value=date(2006, 1, 1), max_value=date(2035, 1, 1))
inclination = st.sidebar.slider("Orbit Inclination (degrees)", 0.0, 100.0, 51.6, step=0.1)


@st.cache_data(max_entries=50, show_spinner=False)
def solar_prediction(start_date, altitude, Cd_mean, area, mass, inclination):
    best = solar_lifetimes(start_date, altitude, Cd_mean, area, mass, inclination=inclination)
    alts, Cds, densities = _draw_samples(altitude, Cd_mean, 1000, 42)
    runs = solar_lifetimes(start_date, alts, Cds, area, mass, densities, inclination=inclination)
    return best, runs


def solar_data_years(start_date):
    """Years from start_date until the solar forecast ends."""
    last = load_solar_activity()["last"]
    return (date(last.year, 1, 1) - start_date).days / 365.25 - 0.1


@st.cache_data(max_entries=50, show_spinner=False)
def solar_decision(start_date, inclination, altitude, mass, Cd_mean, years, confidence):
    settings = dict(altitude_km=altitude, mass=mass, Cd_mean=Cd_mean, compliance_years=years, n_runs=5000)
    solar = dict(start_date=start_date, inclination=inclination, max_years=min(30.0, solar_data_years(start_date)))
    result = find_minimum_sail_area(confidence=confidence, **settings, **solar)
    fixed = find_minimum_sail_area(confidence=confidence, **settings)
    sweep = sail_area_sweep(**settings, **solar)
    return result, fixed, sweep


tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(["Single Decay", "Monte Carlo", "Sensitivity", "Bayesian Update", "Knowledge Graph", "Decision Intelligence", "Possibilistic Analysis"])
with tab1:
    st.header("Deterministic Decay Simulation")
    result = simulate_decay(altitude, Cd_mean, area, mass)
    lifetime = result["lifetime_years"]
    col1, col2 = st.columns(2)
    with col1:
        if lifetime <= 5.0:
            st.success(f"Lifetime:  {lifetime:.2f} years - COMPLIANT")
        else:
            st.error(f"Lifetime:  {lifetime:.2f} years - NON-COMPLIANT")
    with col2:
        st.metric("Re-entry Time", f"{lifetime:.2f} years")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(result["times_years"], result["altitudes"], color="#2563eb")
    ax.axhline(y=120, color="red", linestyle="--", label="Re-entry (120 km)")
    ax.set_xlabel("Time (years)")
    ax.set_ylabel("Altitude (km)")
    ax.set_title("Orbital Decay Over Time")
    ax.legend()
    ax.grid(True, alpha=0.3)
    st.pyplot(fig)
    st.caption("The result above assumes average solar activity that never changes.")

    st.subheader("Prediction with solar activity")
    if st.button("Run Solar Prediction"):
        with st.spinner("Building the atmosphere for each year. This can take a minute..."):
            best, runs = solar_prediction(start_date, altitude, Cd_mean, area, mass, inclination)
        solar = load_solar_activity()
        data_years = solar_data_years(start_date)

        def show_years(y):
            return f"{y:.2f} yr" if y < data_years else f"Over {int(data_years)} yr"

        low, high = np.percentile(runs, [5, 95])
        col1, col2, col3 = st.columns(3)
        col1.metric("Best Estimate", show_years(best))
        likely = show_years(low) if low >= data_years else f"{show_years(low)} to {show_years(high)}"
        col2.metric("Likely Range (90%)", likely)
        col3.metric("Chance of Meeting 5-Year Rule", f"{100 * np.mean(runs <= 5.0):.0f}%")
        if (solar["last_observed"] - start_date).days < min(high, data_years) * 365.25:
            st.warning(
                f"Solar activity after {solar['last_observed']} is a forecast, not a measurement. "
                "The range does not include the chance that the forecast is wrong."
            )

with tab2:
    st.header("Monte Carlo Uncertainty Analysis")
    if st.button("Run Monte Carlo Simulation"):
        with st.spinner(f"Running {n_runs} simulations..."):
            mc = run_monte_carlo(altitude, Cd_mean, area, mass, n_runs=n_runs)
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Mean Lifetime", f"{mc['mean']:.2f} yr")
        with col2:
            st.metric("95th Percentile", f"{mc['p95']:.2f} yr")
        with col3:
            if mc["compliance_pct"] >= 95:
                st.metric("FCC Compliance", f"{mc['compliance_pct']:.1f}%")
            else:
                st.metric("FCC Compliance", f"{mc['compliance_pct']:.1f}%")
                st.warning("Below 95% confidence threshold")

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))

        ax1.hist(mc["lifetimes"], bins=40, color="#2563eb",
                 edgecolor="white", alpha=0.8)
        ax1.axvline(x=5.0, color="red", linestyle="--",
                    label="FCC 5-year limit")
        ax1.axvline(x=mc["mean"], color="orange", linestyle="--",
                    label=f"Mean: {mc['mean']:.2f} yr")
        ax1.set_xlabel("Lifetime (years)")
        ax1.set_ylabel("Count")
        ax1.set_title("Lifetime Distribution")
        ax1.legend()
        ax1.grid(True, alpha=0.3)

        percentiles = [mc["p5"], mc["p50"], mc["p95"]]
        labels = ["P5", "P50", "P95"]
        colors = ["#22c55e", "#2563eb", "#ef4444"]
        ax2.barh(labels, percentiles, color=colors)
        ax2.axvline(x=5.0, color="red", linestyle="--",
                    label="FCC limit")
        ax2.set_xlabel("Lifetime (years)")
        ax2.set_title("Percentile Summary")
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        st.pyplot(fig)

        st.session_state["mc_results"] = mc

with tab3:
    st.header("Sobol Sensitivity Analysis")
    N_sobol = st.selectbox("Saltelli samples (N)", [64, 128, 256], index=1)
    if st.button("Run Sensitivity Analysis"):
        with st.spinner(
            f"Running {N_sobol * 8} simulations for Sobol indices..."
        ):
            sa = run_sensitivity(altitude, area, mass, N=N_sobol)

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))

        x = np.arange(len(sa["names"]))
        ax1.bar(x, sa["S1"], color="#2563eb")
        ax1.set_xticks(x)
        ax1.set_xticklabels(sa["names"])
        ax1.set_ylabel("First-Order Sobol Index")
        ax1.set_title("Main Effects")
        ax1.set_ylim(0, 1)
        ax1.grid(True, alpha=0.3)

        ax2.bar(x, sa["ST"], color="#7c3aed")
        ax2.set_xticks(x)
        ax2.set_xticklabels(sa["names"])
        ax2.set_ylabel("Total-Order Sobol Index")
        ax2.set_title("Total Effects (incl. interactions)")
        ax2.set_ylim(0, 1)
        ax2.grid(True, alpha=0.3)

        st.pyplot(fig)

        st.markdown("### Interpretation")
        dominant = sa["names"][np.argmax(sa["S1"])]
        st.write(
            f"**{dominant}** is the dominant source of uncertainty, "
            f"accounting for {sa['S1'][np.argmax(sa['S1'])]:.1%} "
            f"of total variance."
        )

with tab4:
    st.header("Bayesian Update with Observed Data")
    st.markdown(
        "Simulate observing a satellite's actual decay rate, "
        "then update the Monte Carlo predictions."
    )

    observed_rate = st.slider(
        "Observed Decay Rate (km/year)", 10.0, 500.0, 100.0, step=10.0
    )
    obs_uncertainty = st.slider(
        "Observation Uncertainty", 0.1, 1.0, 0.5, step=0.1
    )

    if st.button("Run Bayesian Update"):
        with st.spinner("Running Monte Carlo + Bayesian update..."):
            mc = run_monte_carlo(
                altitude, Cd_mean, area, mass, n_runs=500
            )
            prior = mc["lifetimes"]
            altitude_drop = altitude - 120.0
            predicted_rates = altitude_drop / prior

            posterior = bayesian_update(
                prior, observed_rate, predicted_rates,
                uncertainty=obs_uncertainty
            )

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### Prior (model only)")
            st.write(f"Mean: {np.mean(prior):.2f} years")
            st.write(f"Std: {np.std(prior):.2f} years")
            st.write(
                f"P5-P95: {np.percentile(prior, 5):.2f} "
                f"- {np.percentile(prior, 95):.2f} years"
            )
        with col2:
            st.markdown("### Posterior (model + observation)")
            st.write(f"Mean: {posterior['posterior_mean']:.2f} years")
            st.write(f"Std: {posterior['posterior_std']:.2f} years")
            st.write(
                f"P5-P95: {posterior['posterior_p5']:.2f} "
                f"- {posterior['posterior_p95']:.2f} years"
            )
            st.write(
                f"Effective sample size: "
                f"{posterior['effective_sample_size']:.0f} / 500"
            )

        fig, ax = plt.subplots(figsize=(8, 4))
        ax.hist(prior, bins=30, alpha=0.5, color="#2563eb",
                label="Prior", density=True)
        ax.hist(posterior["posterior_samples"], bins=30, alpha=0.5,
                color="#22c55e", label="Posterior", density=True)
        ax.set_xlabel("Lifetime (years)")
        ax.set_ylabel("Density")
        ax.set_title("Prior vs Posterior Lifetime Distribution")
        ax.legend()
        ax.grid(True, alpha=0.3)
        st.pyplot(fig)

with tab5:
    st.header("Satellite-Regulation Knowledge Graph")
    G = build_graph()

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Nodes", G.number_of_nodes())
    with col2:
        st.metric("Edges", G.number_of_edges())

    regulator = st.selectbox("Select Regulator", ["FCC", "ITU", "ESA"])
    sats = query_by_regulator(G, regulator)
    rule = G.nodes[regulator].get("disposal_rule_years", "N/A")
    st.write(
        f"**{regulator}** {rule}-year disposal rule applies to:"
    )
    for sat in sats:
        attrs = G.nodes[sat]
        sail = ("with drag sail" if attrs.get("has_drag_sail")
                else "no drag sail")
        st.write(f"- {sat} ({attrs['altitude_km']} km, {sail})")

    st.markdown("### All Relationships")
    for src, tgt, data in G.edges(data=True):
        rel = data.get("relation", "?")
        st.text(f"{src} --[{rel}]--> {tgt}")

with tab6:
    st.header("Decision Intelligence")
    st.write("Find the minimum drag sail area needed for FCC 5-year compliance.")
    st.caption(
        f"Uses the solar activity model for a satellite that starts falling on {start_date} at "
        f"{inclination:.1f} degrees inclination. Change both in the sidebar."
    )
    col1, col2 = st.columns(2)
    with col1:
        d_altitude = st.number_input("Altitude (km)", value=500.0, min_value=200.0, max_value=1000.0, step=10.0, key="d_alt")
        d_mass = st.number_input("Satellite Mass (kg)", value=150.0, min_value=1.0, max_value=10000.0, step=10.0, key="d_mass")
    with col2:
        d_Cd = st.number_input("Drag Coefficient (Cd)", value=2.2, min_value=0.1, max_value=4.0, step=0.1, key="d_cd")
        d_confidence = st.slider("Confidence Target", min_value=0.80, max_value=0.99, value=0.95, step=0.01, key="d_conf")

    d_years = st.number_input("Compliance Window (years)", value=5.0, min_value=1.0, max_value=25.0, step=1.0, key="d_years")

    if st.button("Find Minimum Sail Area", key="d_run"):
        d_data_years = solar_data_years(start_date)
        if d_years >= d_data_years:
            st.error(
                f"The solar forecast only covers {d_data_years:.1f} years after {start_date}. "
                "Choose a shorter compliance window or an earlier start date."
            )
        else:
            with st.spinner("Testing sail sizes with the solar model. This can take a minute..."):
                result, fixed, sweep = solar_decision(
                    start_date, inclination, d_altitude, d_mass, d_Cd, d_years, d_confidence
                )

            if result["feasible"]:
                st.success(result["message"])
                r1, r2, r3 = st.columns(3)
                r1.metric("Recommended Sail Area", f"{result['recommended_area_m2']:.1f} m²")
                r2.metric("Compliance Achieved", f"{result['compliance_fraction']:.1%}")
                r3.metric("Mean Lifetime", f"{result['mean_lifetime']:.2f} yr")
            else:
                st.error(result["message"])

            if fixed["feasible"]:
                st.write(
                    f"For comparison, a model with average solar activity that never changes "
                    f"would recommend {fixed['recommended_area_m2']:.1f} m²."
                )
            last_observed = load_solar_activity()["last_observed"]
            if (last_observed - start_date).days < d_years * 365.25:
                st.warning(
                    f"Solar activity after {last_observed} is a forecast. If the Sun is quieter "
                    "than forecast, the sail would need to be larger than shown here."
                )

            st.subheader("Compliance vs Sail Area")
            import pandas as pd
            df = pd.DataFrame(sweep)
            df.columns = ["Area (m²)", "Compliance", "Mean Lifetime (yr)", "P95 Lifetime (yr)"]

            st.line_chart(df, x="Area (m²)", y="Compliance")
            st.dataframe(df, use_container_width=True)
            st.caption(f"Lifetimes are cut off at {min(30.0, d_data_years):.1f} years.")

with tab7:
    st.header("Possibilistic Compliance Analysis")
    st.write("Possibility theory approach. No assumed distributions, just what the evidence supports.")

    col1, col2 = st.columns(2)
    with col1:
        p_altitude = st.number_input("Altitude (km)", value=500.0, min_value=200.0, max_value=1000.0, step=10.0, key="p_alt")
        p_mass = st.number_input("Satellite Mass (kg)", value=150.0, min_value=1.0, max_value=10000.0, step=10.0, key="p_mass")
    with col2:
        p_area = st.number_input("Sail Area (m²)", value=2.0, min_value=0.1, max_value=50.0, step=0.5, key="p_area")
        p_years = st.number_input("Compliance Window (years)", value=5.0, min_value=1.0, max_value=25.0, step=1.0, key="p_years")

    if st.button("Run Possibilistic Analysis", key="p_run"):
        with st.spinner("Computing possibility and necessity of compliance..."):
            result = possibilistic_compliance(
                altitude_km=p_altitude,
                mass=p_mass,
                A_eff=p_area,
                compliance_years=p_years,
            )

        r1, r2, r3 = st.columns(3)
        r1.metric("Possibility", f"{result['possibility']:.2f}")
        r2.metric("Necessity", f"{result['necessity']:.2f}")
        r3.metric("Epistemic Gap", f"{result['epistemic_gap']:.2f}")

        st.info(
            "**Possibility** = Can the satellite comply? (optimistic bound)\n\n"
            "**Necessity** = How much our lack of knowledge affects the answer (conservative bound)\n\n"
            "**Epistemic Gap** = Uncertainty that probabilistic analysis hides"
        )

        st.subheader("Alpha-Cut Analysis")
        import pandas as pd
        df = pd.DataFrame(result["alpha_results"])
        df = df[["alpha", "best_lifetime", "worst_lifetime"]]
        df.columns = ["Alpha Level", "Best Case (yr)", "Worst Case (yr)"]

        st.line_chart(df, x="Alpha Level", y=["Best Case (yr)", "Worst Case (yr)"])
        st.dataframe(df, use_container_width=True)