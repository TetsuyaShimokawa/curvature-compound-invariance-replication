# -*- coding: utf-8 -*-
# Replication-package copy of
#   prelec_review_package_20260729/.../formal75_analysis/generate_main_figures_1_and_4.py
# Only the input and output paths were changed: the inputs are read from
# source/reference/ and the figures are written to output/figures/.
"""Generate the revised Main Figures 1 and 4 from verified manuscript outputs.

Figure 1 is a schematic of the implemented four-step Compound Invariance task.
Figure 4 uses the saved point estimate and all 2,000 participant-bootstrap draws
from the primary normalized-CE interval-likelihood model.  The plotting inputs
are checked against ``curve_grid.csv`` before any file is written.
"""

from __future__ import annotations

import math
import os
import tempfile
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "prelec_main_figure_cache")
)
os.environ.setdefault(
    "XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "prelec_main_figure_font_cache")
)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Rectangle


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REFERENCE = ROOT / "source" / "reference"
FIGURES = ROOT / "output" / "figures"

CURVE_GRID_FILE = REFERENCE / "curve_grid.csv"
POINT_FILE = REFERENCE / "primary_point_estimates.csv"
BOOTSTRAP_FILE = REFERENCE / "primary_bootstrap_draws.csv"
OBSERVED_LEVEL_CHECK_FILE = REFERENCE / "gender_weight_profile_points.csv"

OBSERVED_PROBABILITIES = np.array(
    [0.10, 0.15, 0.20, 0.25, 0.33, 0.40, 0.50, 0.60, 0.67, 0.75, 0.90],
    dtype=float,
)

A_BLUE = "#2166AC"
B_RED = "#B2182B"
NCP_BLUE = A_BLUE
TP_ORANGE = "#D55E00"
NCP_BLUE_DARK = "#174A7E"
TP_ORANGE_DARK = "#A54200"
NEUTRAL_GREY = "#8A8D91"
INK = "#2B2B2B"
GRID = "#E6E6E6"
PALE_BLUE = to_rgba(A_BLUE, 0.12)
PALE_RED = to_rgba(B_RED, 0.12)


def configure_plotting() -> None:
    """Apply the manuscript-wide static-figure style."""
    plt.rcParams.update(
        {
            "font.family": "STIXGeneral",
            "mathtext.fontset": "stix",
            "font.size": 9,
            "axes.labelsize": 9.5,
            "axes.titlesize": 10.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.2,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.8,
            "axes.edgecolor": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "text.color": INK,
            "axes.labelcolor": INK,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
        }
    )


def save_figure(fig: plt.Figure, stem: str) -> list[Path]:
    """Save vector PDF/SVG plus a 600 dpi PNG preview."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    outputs = [
        FIGURES / f"{stem}.pdf",
        FIGURES / f"{stem}.svg",
        FIGURES / f"{stem}.png",
    ]
    fig.savefig(outputs[0], format="pdf", bbox_inches="tight")
    fig.savefig(outputs[1], format="svg", bbox_inches="tight")
    fig.savefig(outputs[2], format="png", dpi=600, bbox_inches="tight")
    plt.close(fig)
    for path in outputs:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Figure export failed: {path}")
    return outputs


def _lottery_box(
    axis: plt.Axes,
    x: float,
    label: str,
    expression: str,
    *,
    edge: str,
    face: tuple[float, float, float, float],
) -> None:
    width, height, y = 0.40, 0.27, 0.47
    axis.add_patch(
        Rectangle(
            (x, y),
            width,
            height,
            linewidth=0.9,
            edgecolor=edge,
            facecolor=face,
        )
    )
    axis.text(
        x + width / 2,
        y + height * 0.72,
        label,
        ha="center",
        va="center",
        fontsize=8.6,
        fontweight="bold",
        color=edge,
    )
    axis.text(
        x + width / 2,
        y + height * 0.37,
        expression,
        ha="center",
        va="center",
        fontsize=15,
        color=INK,
        usetex="\\underline" in expression,
    )


def _elicited_value_tag(axis: plt.Axes, variable: str, destination: str) -> None:
    """Identify the participant-elicited value and its next use."""
    axis.text(
        0.50,
        0.125,
        rf"Participant-elicited value: $\underline{{{variable}}}$",
        ha="center",
        va="center",
        fontsize=8.8,
        color=INK,
        usetex=True,
    )
    axis.text(
        0.50,
        0.035,
        f"Carried forward to {destination}",
        ha="center",
        va="center",
        fontsize=8.2,
        color=NEUTRAL_GREY,
    )


def _figure_arrow(
    fig: plt.Figure,
    start: tuple[float, float],
    end: tuple[float, float],
    label: str,
    *,
    label_offset: tuple[float, float] = (0.0, 0.0),
) -> None:
    arrow = FancyArrowPatch(
        start,
        end,
        transform=fig.transFigure,
        arrowstyle="-|>",
        mutation_scale=10,
        linewidth=0.9,
        color=NEUTRAL_GREY,
        connectionstyle="arc3,rad=0.0",
        clip_on=False,
        zorder=20,
    )
    fig.add_artist(arrow)
    midpoint = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    fig.text(
        midpoint[0] + label_offset[0],
        midpoint[1] + label_offset[1],
        label,
        ha="center",
        va="center",
        fontsize=10,
        color=INK,
        usetex="\\underline" in label,
        zorder=21,
    )


def make_figure_1() -> list[Path]:
    """Draw the four linked elicitation steps without a webpage-like UI."""
    fig, axes = plt.subplots(2, 2, figsize=(7.20, 5.25))
    fig.text(
        0.5,
        0.972,
        r"$L(a,z)$ pays $z$ with probability $a$ and zero otherwise",
        ha="center",
        va="top",
        fontsize=9.5,
        color=INK,
    )

    panels = [
        (
            "(a) Step 1",
            r"$L(p,x)$",
            r"$L(q,\underline{y})$",
            r"$w(p)u(x)=w(q)u(\underline{y})$",
            "y",
            "Step 2",
        ),
        (
            "(b) Step 2",
            r"$L(r,x)$",
            r"$L(\underline{s},\underline{y})$",
            r"$w(r)u(x)=w(\underline{s})u(\underline{y})$",
            "s",
            "Step 4",
        ),
        (
            "(c) Step 3",
            r"$L(p^N,x')$",
            r"$L(q^N,\underline{y'})$",
            r"$w(p^N)u(x')=w(q^N)u(\underline{y'})$",
            "y'",
            "Step 4",
        ),
    ]

    for axis in axes.flat:
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
        axis.axis("off")

    for axis, (title, lottery_a, lottery_b, relation, elicited, destination) in zip(
        axes.flat[:3], panels, strict=True
    ):
        axis.text(
            0.01,
            0.94,
            title,
            ha="left",
            va="top",
            fontsize=11,
            fontweight="bold",
        )
        _lottery_box(
            axis,
            0.035,
            "Lottery A",
            lottery_a,
            edge=A_BLUE,
            face=PALE_BLUE,
        )
        _lottery_box(
            axis,
            0.565,
            "Lottery B",
            lottery_b,
            edge=B_RED,
            face=PALE_RED,
        )
        axis.text(0.50, 0.605, "vs", ha="center", va="center", fontsize=9.5)
        axis.text(
            0.50,
            0.31,
            relation,
            ha="center",
            va="center",
            fontsize=12.3,
            color=INK,
            usetex="\\underline" in relation,
        )
        _elicited_value_tag(axis, elicited, destination)

    step4 = axes.flat[3]
    step4.text(
        0.01,
        0.94,
        "(d) Step 4",
        ha="left",
        va="top",
        fontsize=11,
        fontweight="bold",
    )
    _lottery_box(
        step4,
        0.035,
        "Lottery A",
        r"$L(r^N,x')$",
        edge=A_BLUE,
        face=PALE_BLUE,
    )
    _lottery_box(
        step4,
        0.565,
        "Lottery B",
        r"$L(\underline{s}^{N},\underline{y'})$",
        edge=B_RED,
        face=PALE_RED,
    )
    step4.text(0.50, 0.605, "vs", ha="center", va="center", fontsize=9.5)
    step4.text(
        0.50,
        0.325,
        r"CI prediction: Approximately indifferent",
        ha="center",
        va="center",
        fontsize=11.2,
        fontweight="bold",
        color=A_BLUE,
    )
    step4.text(
        0.50,
        0.17,
        r"$r^N>\underline{s}^{N},\qquad x'\leq \underline{y'}$",
        ha="center",
        va="center",
        fontsize=12.5,
        color=INK,
        usetex=True,
    )

    fig.text(
        0.50,
        0.018,
        "Underlined variables are elicited from the participant's responses "
        "and are carried forward as inputs to subsequent steps.",
        ha="center",
        va="bottom",
        fontsize=8.2,
        fontstyle="italic",
        color=INK,
    )
    fig.subplots_adjust(
        left=0.035,
        right=0.985,
        top=0.92,
        bottom=0.095,
        wspace=0.20,
        hspace=0.30,
    )
    fig.canvas.draw()

    box1, box2, box3, box4 = [axis.get_position() for axis in axes.flat]
    y_top_flow = box1.y0 + 0.065 * box1.height
    y_bottom_flow = box3.y0 + 0.065 * box3.height
    _figure_arrow(
        fig,
        (box1.x1 - 0.035 * box1.width, y_top_flow),
        (box2.x0 + 0.035 * box2.width, y_top_flow),
        r"$\underline{y}$",
        label_offset=(0.0, 0.026),
    )
    step2_to_step4_x = box2.x0 + 0.82 * box2.width
    _figure_arrow(
        fig,
        (step2_to_step4_x, box2.y0 + 0.055 * box2.height),
        (step2_to_step4_x, box4.y1 - 0.02 * box4.height),
        r"$\underline{s}$",
        label_offset=(0.020, 0.0),
    )
    _figure_arrow(
        fig,
        (box3.x1 - 0.035 * box3.width, y_bottom_flow),
        (box4.x0 + 0.035 * box4.width, y_bottom_flow),
        r"$\underline{y'}$",
        label_offset=(0.0, 0.026),
    )

    return save_figure(fig, "figure_1_ci_task_structure")


def prelec(probability: np.ndarray, gamma: np.ndarray, delta: np.ndarray) -> np.ndarray:
    return np.exp(-delta * np.power(-np.log(probability), gamma))


def load_and_validate_pwf() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reconstruct fitted curves, theoretical endpoints, and observed-level effects."""
    grid = pd.read_csv(CURVE_GRID_FILE).sort_values("objective_probability")
    point_table = pd.read_csv(POINT_FILE)
    draws = pd.read_csv(BOOTSTRAP_FILE)

    if len(grid) != 99 or not np.isclose(grid["objective_probability"].min(), 0.01):
        raise ValueError("curve_grid.csv must contain the verified 0.01 to 0.99 grid.")
    if len(point_table) != 1 or int(point_table.iloc[0]["participants"]) != 75:
        raise ValueError("Expected one point-estimate row for 75 participants.")
    if int(point_table.iloc[0]["tasks"]) != 900 or len(draws) != 2_000:
        raise ValueError("Expected 900 tasks and 2,000 participant-bootstrap draws.")
    if not draws["optimizer_success"].astype(bool).all():
        raise ValueError("At least one retained participant-bootstrap fit did not converge.")

    if OBSERVED_LEVEL_CHECK_FILE.is_file():
        observed_check = np.sort(
            pd.read_csv(OBSERVED_LEVEL_CHECK_FILE)["objective_probability"].unique()
        )
        if not np.allclose(observed_check, OBSERVED_PROBABILITIES, atol=1e-12):
            raise ValueError("The eleven observed probability levels do not match the task outputs.")

    point = point_table.iloc[0]
    probabilities = grid["objective_probability"].to_numpy(float)
    full_ncp = prelec(
        probabilities,
        np.asarray(point.gamma_no_cp),
        np.asarray(point.delta_no_cp),
    )
    full_tp = prelec(
        probabilities,
        np.asarray(point.gamma_time_pressure),
        np.asarray(point.delta_time_pressure),
    )
    if not np.allclose(grid["w_no_cognitive_pressure"], full_ncp, atol=1e-12, rtol=0.0):
        raise ValueError("Stored no-pressure curve values differ from the fitted model.")
    if not np.allclose(grid["w_time_pressure"], full_tp, atol=1e-12, rtol=0.0):
        raise ValueError("Stored time-pressure curve values differ from the fitted model.")

    boundary_rows = pd.DataFrame(
        {
            "objective_probability": [0.0, 1.0],
            "w_no_cognitive_pressure": [0.0, 1.0],
            "w_time_pressure": [0.0, 1.0],
            "difference": [0.0, 0.0],
        }
    )
    curve_grid = pd.concat(
        [boundary_rows.iloc[[0]], grid, boundary_rows.iloc[[1]]],
        ignore_index=True,
        sort=False,
    )
    if not np.allclose(
        curve_grid.iloc[[0, -1]][
            ["objective_probability", "w_no_cognitive_pressure", "w_time_pressure"]
        ].to_numpy(float),
        np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]),
        atol=0.0,
        rtol=0.0,
    ):
        raise ValueError("The theoretical probability-weighting endpoints are incorrect.")

    selected_rows = []
    for probability in OBSERVED_PROBABILITIES:
        matched = grid.loc[np.isclose(grid["objective_probability"], probability, atol=1e-12)]
        if len(matched) != 1:
            raise ValueError(f"Could not identify grid row for p={probability:.2f}.")
        stored = matched.iloc[0]

        p_scalar = np.asarray(probability, dtype=float)
        ncp_point = float(prelec(p_scalar, np.asarray(point.gamma_no_cp), np.asarray(point.delta_no_cp)))
        tp_point = float(
            prelec(p_scalar, np.asarray(point.gamma_time_pressure), np.asarray(point.delta_time_pressure))
        )
        ncp_draws = prelec(
            p_scalar,
            draws["gamma_no_cp"].to_numpy(float),
            draws["delta_no_cp"].to_numpy(float),
        )
        tp_draws = prelec(
            p_scalar,
            draws["gamma_time_pressure"].to_numpy(float),
            draws["delta_time_pressure"].to_numpy(float),
        )
        difference_draws = tp_draws - ncp_draws
        recomputed = {
            "objective_probability": probability,
            "w_no_cognitive_pressure": ncp_point,
            "w_no_cognitive_pressure_ci95_low": float(np.quantile(ncp_draws, 0.025)),
            "w_no_cognitive_pressure_ci95_high": float(np.quantile(ncp_draws, 0.975)),
            "w_time_pressure": tp_point,
            "w_time_pressure_ci95_low": float(np.quantile(tp_draws, 0.025)),
            "w_time_pressure_ci95_high": float(np.quantile(tp_draws, 0.975)),
            "difference": tp_point - ncp_point,
            "difference_ci95_low": float(np.quantile(difference_draws, 0.025)),
            "difference_ci95_high": float(np.quantile(difference_draws, 0.975)),
        }
        for column, value in recomputed.items():
            if column == "objective_probability":
                continue
            if not math.isclose(float(stored[column]), value, abs_tol=1e-12):
                raise ValueError(f"Recomputed {column} differs at p={probability:.2f}.")
        selected_rows.append(recomputed)

    observed = pd.DataFrame(selected_rows)
    anchors = observed.set_index("objective_probability")["difference"]
    expected = {0.10: 0.08971352270987373, 0.50: 0.001194110929119696, 0.90: -0.08954841896545418}
    for probability, value in expected.items():
        if not math.isclose(float(anchors.loc[probability]), value, abs_tol=1e-12):
            raise ValueError(f"Manuscript anchor differs at p={probability:.2f}.")

    return curve_grid, observed


def _probability_ticks(axis: plt.Axes, *, include_boundaries: bool = False) -> None:
    ticks = [0.10, 0.30, 0.50, 0.70, 0.90]
    labels = [f"{value:.2f}".lstrip("0") for value in ticks]
    if include_boundaries:
        ticks = [0.0, *ticks, 1.0]
        labels = ["0", *labels, "1"]
    axis.set_xticks(ticks, labels)


def make_figure_4() -> list[Path]:
    """Plot fitted PWFs with theoretical endpoints and observed-level effects."""
    grid, observed = load_and_validate_pwf()
    p_grid = grid["objective_probability"].to_numpy(float)
    p_observed = observed["objective_probability"].to_numpy(float)

    fig, (curve_axis, effect_axis) = plt.subplots(
        1,
        2,
        figsize=(7.10, 3.35),
        gridspec_kw={"width_ratios": [1.07, 0.93], "wspace": 0.34},
    )

    curve_axis.plot(
        p_grid,
        p_grid,
        color=NEUTRAL_GREY,
        linewidth=0.9,
        linestyle=":",
        label="Linear weighting",
        zorder=1,
    )
    curve_axis.plot(
        p_grid,
        grid["w_no_cognitive_pressure"].to_numpy(float),
        color=NCP_BLUE,
        linewidth=1.45,
        linestyle="-",
        label="No cognitive pressure",
        zorder=2,
    )
    curve_axis.plot(
        p_grid,
        grid["w_time_pressure"].to_numpy(float),
        color=TP_ORANGE,
        linewidth=1.45,
        linestyle="--",
        label="Time pressure",
        zorder=2,
    )
    curve_axis.plot(
        p_observed,
        observed["w_no_cognitive_pressure"],
        linestyle="none",
        marker="o",
        markersize=3.7,
        markerfacecolor="white",
        markeredgecolor=NCP_BLUE_DARK,
        markeredgewidth=0.85,
        zorder=3,
    )
    curve_axis.plot(
        p_observed,
        observed["w_time_pressure"],
        linestyle="none",
        marker="^",
        markersize=4.1,
        markerfacecolor="white",
        markeredgecolor=TP_ORANGE_DARK,
        markeredgewidth=0.85,
        zorder=3,
    )
    curve_axis.set_xlim(0.0, 1.0)
    curve_axis.set_ylim(0.0, 1.0)
    curve_axis.set_xlabel(r"Objective probability, $p$")
    curve_axis.set_ylabel(r"Decision weight, $w(p)$")
    _probability_ticks(curve_axis, include_boundaries=True)
    curve_axis.set_yticks(np.linspace(0, 1, 6))
    curve_axis.grid(axis="y", color=GRID, linewidth=0.6, zorder=0)
    curve_axis.set_title(
        "(a) Decision-weight functions", loc="left", fontsize=10.5, fontweight="bold", pad=6
    )
    legend_handles = [
        Line2D(
            [],
            [],
            color=NEUTRAL_GREY,
            linewidth=0.9,
            linestyle=":",
            label="Linear weighting",
        ),
        Line2D(
            [],
            [],
            color=NCP_BLUE,
            linewidth=1.45,
            linestyle="-",
            marker="o",
            markersize=3.7,
            markerfacecolor="white",
            markeredgecolor=NCP_BLUE_DARK,
            markeredgewidth=0.85,
            label="No cognitive pressure",
        ),
        Line2D(
            [],
            [],
            color=TP_ORANGE,
            linewidth=1.45,
            linestyle="--",
            marker="^",
            markersize=4.1,
            markerfacecolor="white",
            markeredgecolor=TP_ORANGE_DARK,
            markeredgewidth=0.85,
            label="Time pressure",
        ),
    ]
    curve_axis.legend(
        handles=legend_handles,
        loc="upper left",
        frameon=False,
        handlelength=2.5,
        borderaxespad=0.2,
    )

    effect_axis.axhline(0, color=NEUTRAL_GREY, linewidth=0.9, linestyle=":", zorder=1)
    effect = observed["difference"].to_numpy(float)
    effect_low = observed["difference_ci95_low"].to_numpy(float)
    effect_high = observed["difference_ci95_high"].to_numpy(float)
    effect_axis.plot(
        p_observed,
        effect,
        color=TP_ORANGE,
        linewidth=0.9,
        linestyle="-",
        zorder=2,
    )
    effect_axis.errorbar(
        p_observed,
        effect,
        yerr=np.vstack([effect - effect_low, effect_high - effect]),
        fmt="^",
        color=TP_ORANGE,
        ecolor=TP_ORANGE,
        elinewidth=0.85,
        capsize=2.0,
        capthick=0.85,
        markersize=4.0,
        markerfacecolor="white",
        markeredgecolor=TP_ORANGE_DARK,
        markeredgewidth=0.85,
        zorder=3,
    )
    for probability, label, anchor, offset in (
        (0.10, "+.090", "high", (4, 3)),
        (0.50, "+.001", "high", (0, 3)),
        (0.90, "-.090", "estimate", (-7, -11)),
    ):
        row = observed.loc[np.isclose(observed["objective_probability"], probability)].iloc[0]
        anchor_y = (
            row["difference_ci95_high"] if anchor == "high" else row["difference"]
        )
        effect_axis.annotate(
            label,
            xy=(probability, anchor_y),
            xytext=offset,
            textcoords="offset points",
            ha="left" if offset[0] > 0 else ("right" if offset[0] < 0 else "center"),
            va="bottom" if offset[1] >= 0 else "top",
            fontsize=8.0,
            color=INK,
        )
    effect_axis.set_xlim(0.085, 0.915)
    effect_axis.set_ylim(-0.17, 0.17)
    effect_axis.set_xlabel(r"Objective probability, $p$")
    effect_axis.set_ylabel(r"$\Delta w(p)=w_{\mathrm{TP}}(p)-w_{\mathrm{NCP}}(p)$")
    _probability_ticks(effect_axis)
    effect_axis.set_yticks(np.arange(-0.15, 0.151, 0.05))
    effect_axis.grid(axis="y", color=GRID, linewidth=0.6, zorder=0)
    effect_axis.set_title(
        "(b) Time-pressure effect", loc="left", fontsize=10.5, fontweight="bold", pad=6
    )

    fig.subplots_adjust(left=0.10, right=0.985, top=0.88, bottom=0.20)
    return save_figure(fig, "figure_4_probability_weighting_curves")


def main() -> None:
    configure_plotting()
    figure_1_outputs = make_figure_1()
    figure_4_outputs = make_figure_4()
    print("Figure 1 outputs:")
    for path in figure_1_outputs:
        print(path)
    print("Figure 4 outputs:")
    for path in figure_4_outputs:
        print(path)


if __name__ == "__main__":
    main()
