"use client";

import createPlotlyComponent from "react-plotly.js/factory";

import Plotly from "plotly.js-dist-min";

import type {
  Data,
  Layout,
  Config,
} from "plotly.js";

const Plot = createPlotlyComponent(Plotly);

interface PlotlyChartProps {
  data: Data[];
  layout: Partial<Layout>;
  filename?: string;
}

export default function PlotlyChart({
  data,
  layout,
  filename = "agentic-bi-chart",
}: PlotlyChartProps) {
  const config: Partial<Config> = {
    responsive: true,
    displaylogo: false,
    displayModeBar: true,
    scrollZoom: false,

    toImageButtonOptions: {
      format: "png",
      filename,
      height: 600,
      width: 1000,
      scale: 2,
    },
  };

  return (
    <div className="w-full min-w-0">
      <Plot
        data={data}
        layout={{
          autosize: true,
          height: 360,

          paper_bgcolor: "#ffffff",
          plot_bgcolor: "#ffffff",

          font: {
            family: "Arial, Helvetica, sans-serif",
            size: 12,
            color: "#334155",
          },

          margin: {
            l: 65,
            r: 20,
            t: 40,
            b: 70,
          },

          ...layout,
        }}
        config={config}
        useResizeHandler={true}
        style={{
          width: "100%",
          height: "360px",
        }}
      />
    </div>
  );
}
