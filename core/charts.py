import plotly.graph_objects as go


def resource_loading_figure(loading, snapshot):
    """
    Create a resource loading chart.

    Shows daily resource demand and resource availability.
    """

    fig = go.Figure()

    daily = loading["daily"]

    # Add one demand line for each resource.
    for resource in snapshot["resources"]:

        resource_id = resource["id"]
        resource_name = resource["name"]
        available = resource["available_per_day"]

        demand = daily[resource_id]
        days = list(range(len(demand)))

        # Resource demand line.
        fig.add_trace(
            go.Scatter(
                x=days,
                y=demand,
                mode="lines",
                name=f"{resource_name} - Demand",
                hovertemplate=(
                    "Day: %{x}<br>"
                    "Demand: %{y}<extra></extra>"
                )
            )
        )

        # Resource availability line.
        fig.add_trace(
            go.Scatter(
                x=days,
                y=[available] * len(days),
                mode="lines",
                line=dict(dash="dash"),
                name=f"{resource_name} - Available",
                hovertemplate=(
                    "Day: %{x}<br>"
                    "Available: %{y}<extra></extra>"
                )
            )
        )

    # Chart layout.
    fig.update_layout(
        title="Daily Resource Loading",
        xaxis_title="Project Day",
        yaxis_title="Resource Units",
        hovermode="x unified",
        template="plotly_white",
        legend_title="Resources",
        height=650
    )

    return fig