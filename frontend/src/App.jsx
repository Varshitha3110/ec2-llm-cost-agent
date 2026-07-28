import React, { useState, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer
} from "recharts";
import { 
  ChevronDown, 
  ChevronUp, 
  Info, 
  Activity, 
  AlertCircle, 
  RefreshCw, 
  Calendar, 
  Sparkles,
  FileText
} from "lucide-react";

const API_BASE_URL = "http://3.89.69.103:8000";

export default function App() {
  const [servers, setServers] = useState([]);
  const [llmRecommendation, setLlmRecommendation] = useState(null);
  
  // Lookback window state
  const [days, setDays] = useState(1);
  const [inputDays, setInputDays] = useState(1); // Uncommitted input state

  const [loading, setLoading] = useState(true);                  // Initial load only
  const [isGraphRefreshing, setIsGraphRefreshing] = useState(false); // Silent graph refresh
  const [isAnalyzing, setIsAnalyzing] = useState(false);          // Bedrock AI state
  const [showAiReport, setShowAiReport] = useState(false);        // Collapsible AI toggle
  const [error, setError] = useState(null);
  const [expandedInstance, setExpandedInstance] = useState(null);

  // Fetch telemetry (smooth update without wiping entire page UI)
  const fetchTelemetryOnly = async (isBackground = false, targetDays = days) => {
    if (isBackground) {
      setIsGraphRefreshing(true);
    } else if (servers.length === 0) {
      setLoading(true);
    }
    setError(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/metrics?days=${targetDays}`);
      if (!response.ok) throw new Error(`HTTP Error ${response.status}`);
      const data = await response.json();

      const serversList = Object.keys(data.raw_metrics || {}).map((ip) => {
        const meta = data.ec2_metadata?.[ip] || {};
        const telemetry = data.raw_metrics?.[ip] || {};

        return {
          ip,
          instance_id: meta.instance_id || "Unknown Instance",
          current_instance_type: meta.instance_type || "Unknown",
          telemetry_summary: telemetry,
          recommended_type: "t3.medium (No change)",
          monthly_impact: "$0.00"
        };
      });

      setServers(serversList);
    } catch (err) {
      console.error("Telemetry fetch error:", err);
      setError(err.message || "Failed to load telemetry.");
    } finally {
      setLoading(false);
      setIsGraphRefreshing(false);
    }
  };

  // Trigger Bedrock AI Analysis (On-Demand)
  const runAiAnalysis = async () => {
    setIsAnalyzing(true);
    setShowAiReport(true); // Automatically expand when run
    try {
      const response = await fetch(`${API_BASE_URL}/api/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ days: parseInt(days, 10) })
      });

      if (!response.ok) throw new Error(`HTTP Error ${response.status}`);
      const data = await response.json();

      setLlmRecommendation(data.llm_recommendation);
    } catch (err) {
      console.error("AI Analysis error:", err);
      alert(`AI Analysis Failed: ${err.message}`);
    } finally {
      setIsAnalyzing(false);
    }
  };

  // Apply new days window without full page reload
  const handleApplyDays = () => {
    const val = Math.max(1, Math.min(30, Number(inputDays) || 1));
    setDays(val);
    fetchTelemetryOnly(true, val);
  };

  // Initial page mount
  useEffect(() => {
    fetchTelemetryOnly(false, days);
  }, []);

  // Silent 30s background auto-refresh
  useEffect(() => {
    const interval = setInterval(() => {
      fetchTelemetryOnly(true, days);
    }, 30000);

    return () => clearInterval(interval);
  }, [days]);

  const toggleExpand = (instanceId) => {
    setExpandedInstance((prev) => (prev === instanceId ? null : instanceId));
  };

  if (loading && servers.length === 0) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-6 text-slate-600">
        <Activity className="w-10 h-10 animate-spin text-blue-600 mb-4" />
        <p className="text-lg font-medium">Fetching real-time Prometheus telemetry...</p>
      </div>
    );
  }

  if (error && servers.length === 0) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-6 text-red-600">
        <AlertCircle className="w-12 h-12 mb-3 text-red-500" />
        <p className="text-xl font-bold mb-1">Failed to Load Dashboard</p>
        <p className="text-slate-600 mb-4 text-sm">{error}</p>
        <button
          onClick={() => fetchTelemetryOnly(false, days)}
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition"
        >
          <RefreshCw className="w-4 h-4" /> Retry Connection
        </button>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-100 p-8 font-sans text-slate-800">
      {/* Header Controls */}
      <header className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-900 tracking-tight">EC2 AI Optimization Dashboard</h1>
          <p className="text-slate-500 text-sm mt-1">Real-time telemetry, rightsizing, and cost analysis</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Days Input Selector */}
          <div className="flex items-center gap-2 bg-white px-3 py-2 rounded-xl border border-slate-200 shadow-sm">
            <Calendar className="w-4 h-4 text-slate-500" />
            <label htmlFor="daysInput" className="text-xs font-semibold text-slate-600">
              Evaluation Window:
            </label>
            <input
              id="daysInput"
              type="number"
              min="1"
              max="30"
              value={inputDays}
              onChange={(e) => setInputDays(e.target.value)}
              className="w-12 px-1 py-0.5 text-center text-sm font-bold bg-slate-100 border border-slate-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 text-slate-800"
            />
            <span className="text-xs font-medium text-slate-500">Days</span>
            
            <button
              onClick={handleApplyDays}
              className="ml-1 px-2.5 py-1 text-xs font-semibold bg-slate-800 hover:bg-slate-900 text-white rounded transition"
            >
              Apply
            </button>
          </div>

          {/* ON-DEMAND BEDROCK BUTTON */}
          <button
            onClick={runAiAnalysis}
            disabled={isAnalyzing}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-semibold rounded-xl shadow-md transition disabled:opacity-60 text-sm"
          >
            <Sparkles className={`w-4 h-4 ${isAnalyzing ? "animate-spin" : ""}`} />
            {isAnalyzing ? "Analyzing..." : `Run AI Analysis (${days}d)`}
          </button>
        </div>
      </header>

      {/* AI RECOMMENDATION REPORT PANEL (COLLAPSIBLE + MARKDOWN RENDERED) */}
      {llmRecommendation && (
        <section className="bg-slate-900 text-white rounded-xl shadow-xl mb-8 border border-slate-800 overflow-hidden transition-all">
          {/* Drawer Header Toggle */}
          <div 
            onClick={() => setShowAiReport(!showAiReport)}
            className="flex items-center justify-between p-5 bg-gradient-to-r from-indigo-900/80 to-slate-900 cursor-pointer hover:bg-indigo-950/60 transition"
          >
            <div className="flex items-center gap-3">
              <Sparkles className="w-5 h-5 text-indigo-400" />
              <div>
                <h3 className="font-bold text-base text-slate-100">
                  AWS Bedrock Nova Optimization Insights ({days}-Day Analysis)
                </h3>
                <p className="text-xs text-indigo-300">Click to {showAiReport ? "collapse" : "expand full report"}</p>
              </div>
            </div>

            <button className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 bg-indigo-600/30 border border-indigo-500/40 rounded-lg hover:bg-indigo-600/50 transition">
              <FileText className="w-3.5 h-3.5 text-indigo-300" />
              {showAiReport ? "Hide Report" : "View Report"}
              {showAiReport ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
          </div>

          {/* Formatted Markdown Output */}
          {showAiReport && (
            <div className="p-6 border-t border-slate-800/80 bg-slate-950/70">
              <div className="prose prose-invert prose-indigo max-w-none text-slate-300 text-sm leading-relaxed">
                <ReactMarkdown>{llmRecommendation}</ReactMarkdown>
              </div>
            </div>
          )}
        </section>
      )}

      {/* 1. Rightsizing Recommendations Table */}
      <section className="bg-white rounded-xl shadow-sm border border-slate-200 p-6 mb-8">
        <h2 className="text-lg font-semibold text-slate-800 mb-4">
          Rightsizing Recommendations Summary ({days}-Day Window)
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm border-collapse">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 font-medium">
                <th className="pb-3 px-2">Instance ID / IP</th>
                <th className="pb-3 px-2">Current Type</th>
                <th className="pb-3 px-2">Avg CPU / RAM</th>
                <th className="pb-3 px-2">Recommended Type</th>
                <th className="pb-3 px-2">Monthly Impact</th>
                <th className="pb-3 px-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {servers.map((server) => {
                const isExpanded = expandedInstance === server.instance_id;
                return (
                  <tr key={server.instance_id} className="hover:bg-slate-50 transition">
                    <td className="py-4 px-2 font-medium">
                      <div className="text-slate-900 font-mono font-semibold">{server.instance_id}</div>
                      <div className="text-xs text-slate-400 font-mono">{server.ip}</div>
                    </td>
                    <td className="py-4 px-2 font-mono text-slate-700">{server.current_instance_type}</td>
                    <td className="py-4 px-2 font-semibold text-slate-800">
                      CPU: {server.telemetry_summary?.cpu_avg_percent ?? 0}% | RAM: {server.telemetry_summary?.mem_avg_percent ?? 0}%
                    </td>
                    <td className="py-4 px-2 font-semibold text-blue-600">
                      {server.recommended_type}
                    </td>
                    <td className="py-4 px-2 font-bold text-slate-900">
                      {server.monthly_impact}
                    </td>
                    <td className="py-4 px-2">
                      <button
                        onClick={() => toggleExpand(server.instance_id)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 bg-blue-50 px-3 py-1.5 rounded-md hover:bg-blue-100 transition"
                      >
                        <Info className="w-3.5 h-3.5" />
                        {isExpanded ? "Less Info" : "More Info"}
                        {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* 2. Real Time-Series Telemetry Trends */}
      <section className="mb-8">
        <div className="flex justify-between items-center mb-4">
          <div className="flex items-center gap-3">
            <h2 className="text-lg font-semibold text-slate-800">
              Telemetry Trends (Last {days} Day{days > 1 ? "s" : ""})
            </h2>
            <span className="flex items-center gap-1.5 text-xs text-emerald-600 font-medium bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              Live Telemetry
            </span>
          </div>

          <button
            onClick={() => fetchTelemetryOnly(true, days)}
            disabled={isGraphRefreshing}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white text-slate-700 border border-slate-200 shadow-sm rounded-lg hover:bg-slate-50 transition text-xs font-medium disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-slate-500 ${isGraphRefreshing ? "animate-spin" : ""}`} />
            {isGraphRefreshing ? "Updating..." : "Refresh Graphs"}
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {servers.map((server) => (
            <div key={server.instance_id} className="bg-white rounded-xl shadow-sm border border-slate-200 p-6 relative">
              <div className="flex justify-between items-center mb-4">
                <h3 className="font-mono text-sm font-bold text-slate-800">
                  {server.instance_id} ({server.ip})
                </h3>
                <span className="text-xs font-mono text-slate-400">
                  Samples: {server.telemetry_summary?.samples_count ?? 0} pts
                </span>
              </div>

              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={server.telemetry_summary?.history || []}>
                    <defs>
                      <linearGradient id={`colorCpu-${server.instance_id}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id={`colorMem-${server.instance_id}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="time" stroke="#94a3b8" fontSize={11} tickLine={false} />
                    <YAxis domain={[0, 100]} unit="%" stroke="#94a3b8" fontSize={11} tickLine={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#1e293b",
                        border: "none",
                        borderRadius: "8px",
                        color: "#fff",
                        fontSize: "12px"
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="cpu"
                      name="CPU Usage"
                      stroke="#3b82f6"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill={`url(#colorCpu-${server.instance_id})`}
                    />
                    <Area
                      type="monotone"
                      dataKey="mem"
                      name="RAM Usage"
                      stroke="#10b981"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill={`url(#colorMem-${server.instance_id})`}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}