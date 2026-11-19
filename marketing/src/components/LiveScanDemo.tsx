import React, { useState, useEffect } from "react";
import { ShieldCheck, AlertTriangle, CheckCircle2, GitPullRequest, Sparkles, Terminal } from "lucide-react";

export default function LiveScanDemo() {
  const [activeTab, setActiveTab] = useState<"findings" | "diff">("findings");
  const [analyzed, setAnalyzed] = useState(true);

  return (
    <div className="w-full max-w-4xl mx-auto rounded-xl border border-[#23222E] bg-[#12121A]/90 backdrop-blur-xl shadow-2xl shadow-[#7C3AED]/10 overflow-hidden text-left">
      {/* Window Title Bar */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-[#23222E] bg-[#0E0E15]">
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-[#EF4444]/80" />
          <div className="w-3 h-3 rounded-full bg-[#F59E0B]/80" />
          <div className="w-3 h-3 rounded-full bg-[#10B981]/80" />
          <span className="ml-2 text-xs font-mono text-[#6B6779] flex items-center gap-1.5">
            <GitPullRequest className="w-3.5 h-3.5 text-[#9D7BFA]" />
            PR #142: auth/session.py — Security & Consensus Review
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-[#7C3AED]/20 text-[#9D7BFA] border border-[#7C3AED]/30">
            <Sparkles className="w-3 h-3 animate-pulse" />
            Consensus: 4 Models
          </span>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-[#23222E] bg-[#12121A] text-xs font-medium">
        <button
          onClick={() => setActiveTab("findings")}
          className={`px-4 py-2.5 transition-colors border-b-2 flex items-center gap-1.5 ${
            activeTab === "findings"
              ? "border-[#7C3AED] text-[#F4F3F7] bg-[#1A1A24]"
              : "border-transparent text-[#6B6779] hover:text-[#A29DB1]"
          }`}
        >
          <ShieldCheck className="w-3.5 h-3.5 text-[#10B981]" />
          Validated Findings (2)
        </button>
        <button
          onClick={() => setActiveTab("diff")}
          className={`px-4 py-2.5 transition-colors border-b-2 flex items-center gap-1.5 ${
            activeTab === "diff"
              ? "border-[#7C3AED] text-[#F4F3F7] bg-[#1A1A24]"
              : "border-transparent text-[#6B6779] hover:text-[#A29DB1]"
          }`}
        >
          <Terminal className="w-3.5 h-3.5 text-[#6B6779]" />
          Untrusted Diff Analysis
        </button>
      </div>

      {/* Content */}
      <div className="p-5 font-mono text-xs">
        {activeTab === "findings" ? (
          <div className="space-y-3">
            {/* Finding 1 */}
            <div className="p-3.5 rounded-lg border border-[#E0526C]/30 bg-[#2D141C]/30 flex items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-[#E0526C]/20 text-[#E0526C] border border-[#E0526C]/40">
                    CRITICAL
                  </span>
                  <span className="text-[#F4F3F7] font-semibold">CWE-89: SQL Injection via unescaped f-string</span>
                </div>
                <p className="text-[#A29DB1] text-[11px] font-sans">
                  Line 42 in <code className="text-[#9D7BFA] font-mono">auth/session.py</code> interpolates user input into raw SQL query without bound parameters.
                </p>
                <div className="mt-2 pt-2 border-t border-[#E0526C]/20 text-[11px] text-[#22C55E] flex items-center gap-1 font-sans">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>AI Fix Proposal generated & ready for human approval gate.</span>
                </div>
              </div>
              <span className="text-[10px] text-[#A29DB1] whitespace-nowrap bg-[#12121A] px-2 py-1 rounded border border-[#23222E]">
                Gemini + Claude (100% match)
              </span>
            </div>

            {/* Finding 2 */}
            <div className="p-3.5 rounded-lg border border-[#D97706]/30 bg-[#2B1D0E]/30 flex items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-[#D97706]/20 text-[#F59E0B] border border-[#D97706]/40">
                    MEDIUM
                  </span>
                  <span className="text-[#F4F3F7] font-semibold">CWE-209: Information Exposure Through Exception Message</span>
                </div>
                <p className="text-[#A29DB1] text-[11px] font-sans">
                  Stack trace returned in HTTP 500 responses leaks internal database connection details.
                </p>
              </div>
              <span className="text-[10px] text-[#A29DB1] whitespace-nowrap bg-[#12121A] px-2 py-1 rounded border border-[#23222E]">
                OpenAI + Groq
              </span>
            </div>
          </div>
        ) : (
          <div className="rounded bg-[#0B0B0F] p-4 text-[#A29DB1] leading-relaxed overflow-x-auto">
            <div className="text-[#6B6779]">// Bounded & sanitized diff block</div>
            <div className="text-[#E0526C]">- query = f"SELECT * FROM users WHERE token = '{token}'"</div>
            <div className="text-[#22C55E]">+ query = select(User).where(User.token == token)</div>
            <div className="text-[#6B6779] mt-2">// Deterministic AST check: PASS | Bandit: PASS</div>
          </div>
        )}
      </div>

      {/* Footer bar */}
      <div className="px-4 py-2.5 border-t border-[#23222E] bg-[#0E0E15] flex items-center justify-between text-[11px] text-[#6B6779]">
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-[#10B981] animate-ping" />
          <span>Real-time SSE Stream Connected</span>
        </div>
        <div>FastAPI Async + Mixpanel Modern UI</div>
      </div>
    </div>
  );
}
