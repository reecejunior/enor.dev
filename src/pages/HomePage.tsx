import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Shield, Cpu, Globe, Brain, ArrowRight, Zap, CheckCircle2, Server, Cloud, Copy, Check } from 'lucide-react';

const FEATURES = [
  {
    icon: Shield,
    title: 'PHI Scrubbing',
    description: 'Local tokenization before cloud exposure.',
  },
  {
    icon: Cpu,
    title: 'Hallucination Intercept',
    description: 'Edge-ML catches unsafe outputs instantly.',
  },
  {
    icon: Globe,
    title: 'FHIR-Native',
    description: 'First-class HL7 FHIR R4 interoperability.',
  },
  {
    icon: Brain,
    title: 'Federated Learning',
    description: 'Privacy-preserving training across sites.',
  },
];

const PRICING = [
  {
    name: 'Pay-as-you-go',
    price: '$0.02',
    period: '/call',
    description: 'Includes a 14-day free trial. Perfect for scaling healthcare applications.',
    features: ['Unlimited scaling', 'Ultra-low latency (<10ms)', 'Full HIPAA compliance', 'Community Discord support', 'Basic terminology rules'],
    cta: 'Start free trial',
    highlight: false
  },
  {
    name: 'Enterprise',
    price: '$199',
    period: '/mo',
    description: 'Dedicated infrastructure and SLAs for massive hospital networks.',
    features: ['Unlimited volume included', 'Dedicated local VPC appliance', 'Priority phone & email support', 'Custom regex & terminology', 'BAA & Full Indemnification', 'SOC2 Type II Report'],
    cta: 'Contact sales',
    highlight: true
  }
];

export default function HomePage() {
  const [copied, setCopied] = useState(false);
  const [scrollY, setScrollY] = useState(0);

  useEffect(() => {
    const handleScroll = () => {
      setScrollY(window.scrollY);
    };
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  const handleCopyCode = () => {
    const code = `from enorai import EnorAI\nclient = EnorAI(api_key="enor_live_...")\n# 1. Scrub inbound text\nsafe_text = client.inbound.tokenize(text="Patient John Doe presents with fever.")\n# 2. Call your LLM\nresponse = openai.ChatCompletion.create(messages=[{"role": "user", "content": safe_text}])\n# 3. Validate and re-identify outbound\nfinal_text = client.outbound.detokenize(text=response.choices[0].message.content)`;
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="min-h-screen bg-white dark:bg-zinc-950 text-zinc-900 dark:text-zinc-100 relative overflow-hidden font-sans dev-ambient-spotlight">
      {/* Background Dot & Grid Pattern */}
      <div className="absolute inset-0 bg-grid-pattern opacity-40 dark:opacity-20 pointer-events-none radial-mask-center" />


      {/* Hero Section */}
      <section className="relative z-10 pt-28 lg:pt-36 pb-20 px-6 lg:px-12 max-w-7xl mx-auto">
        <div className="grid lg:grid-cols-12 gap-12 lg:gap-8 items-center">
          {/* Hero Left Content */}
          <div className="lg:col-span-6 max-w-xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-zinc-100 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 mb-6 font-medium">
              <Zap className="w-3.5 h-3.5 text-zinc-900 dark:text-zinc-100" />
              <span>v1.2 now available</span>
              <span className="text-zinc-300 dark:text-zinc-700">|</span>
              <Link to="/docs/overview" className="text-zinc-900 dark:text-zinc-100 hover:underline flex items-center gap-1 font-semibold">
                Read changelog <ArrowRight className="w-3 h-3" />
              </Link>
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100 leading-[1.08] mb-6">
              Build safe <br />
              <span className="text-zinc-500 dark:text-zinc-400">
                healthcare AI.
              </span>
            </h1>

            <p className="text-base sm:text-lg text-zinc-600 dark:text-zinc-400 leading-relaxed mb-8">
              The EnorAI middleware provides deterministic safety rails. Scrub PHI, intercept hallucinations, and stay HIPAA-compliant with just two lines of code.
            </p>

            <div className="flex flex-wrap items-center gap-3">
              <Link
                to="/signup"
                className="dev-btn-primary"
              >
                Get API Key
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/docs/overview"
                className="dev-btn-secondary"
              >
                Read the docs
              </Link>
            </div>
          </div>

          {/* Hero Code Terminal Window */}
          <div className="lg:col-span-6 w-full">
            <div className="code-block">
              <div className="code-block-header">
                <div className="flex items-center gap-2">
                  <div className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
                  <div className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
                  <div className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
                  <span className="ml-2 text-zinc-400 font-mono text-xs">app.py</span>
                </div>
                <button
                  onClick={handleCopyCode}
                  className="flex items-center gap-1 text-zinc-400 hover:text-zinc-200 transition-colors text-[11px] font-mono cursor-pointer"
                  title="Copy snippet"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                  <span>{copied ? 'Copied' : 'Copy'}</span>
                </button>
              </div>
              <div className="code-block-body text-xs sm:text-[13px] font-mono leading-relaxed space-y-2">
                <div><span className="syn-keyword">from</span> enorai <span className="syn-keyword">import</span> EnorAI</div>
                <div className="pt-2"><span className="text-blue-400">client</span> = EnorAI(api_key=<span className="syn-string">"enor_live_..."</span>)</div>

                <div className="pt-3 text-zinc-500 font-italic"># 1. Scrub inbound text</div>
                <div>safe_text = client.inbound.<span className="text-purple-400">tokenize</span>(</div>
                <div className="pl-4">text=<span className="syn-string">"Patient John Doe presents with fever."</span></div>
                <div>)</div>

                <div className="pt-3 text-zinc-500 font-italic"># 2. Call your LLM</div>
                <div>response = openai.ChatCompletion.<span className="text-purple-400">create</span>(</div>
                <div className="pl-4">messages=[&#123;<span className="syn-string">"role"</span>: <span className="syn-string">"user"</span>, <span className="syn-string">"content"</span>: safe_text&#125;]</div>
                <div>)</div>

                <div className="pt-3 text-zinc-500 font-italic"># 3. Validate and re-identify outbound</div>
                <div>final_text = client.outbound.<span className="text-purple-400">detokenize</span>(</div>
                <div className="pl-4">text=response.choices[<span className="syn-number">0</span>].message.content</div>
                <div>)</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Security Middleware Pipeline Diagram */}
      <section className="relative z-10 py-20 px-6 border-y border-zinc-200 dark:border-zinc-800/80 bg-zinc-50/50 dark:bg-zinc-900/30">
        <div className="max-w-4xl mx-auto text-center mb-14">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100 mb-3">The Security Middleware</h2>
          <p className="text-sm sm:text-base text-zinc-600 dark:text-zinc-400 max-w-xl mx-auto">
            EnorAI sits securely between your clinical applications and any cloud LLM provider, ensuring real-time data safety.
          </p>
        </div>

        <div className="max-w-4xl mx-auto">
          <div className="grid md:grid-cols-3 gap-6 items-center">

            {/* Stage 1: Your App */}
            <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-6 text-center shadow-sm">
              <div className="w-10 h-10 rounded-md bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center mx-auto mb-3">
                <Server className="w-5 h-5 text-zinc-700 dark:text-zinc-300" />
              </div>
              <h4 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100 mb-1">Your App</h4>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">Clinical interface</p>
            </div>

            {/* Stage 2: EnorAI Hub (Inbound / Outbound) */}
            <div className="flex flex-col gap-4">
              {/* Inbound */}
              <div className="relative bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-4 text-center shadow-sm">
                <div className="flex items-center justify-center gap-2 mb-1">
                  <Shield className="w-4 h-4 text-zinc-900 dark:text-zinc-100" />
                  <h4 className="font-semibold text-xs text-zinc-900 dark:text-zinc-100">Inbound Scrub</h4>
                </div>
                <p className="text-[11px] text-zinc-500 dark:text-zinc-400">Tokens replace PHI</p>
                {/* Active pulse line */}
                <div className="hidden md:block absolute top-1/2 -left-6 w-6 h-[1px] bg-zinc-300 dark:bg-zinc-700" />
                <div className="hidden md:block absolute top-1/2 -right-6 w-6 h-[1px] bg-zinc-300 dark:bg-zinc-700" />
              </div>

              {/* Outbound */}
              <div className="relative bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-4 text-center shadow-sm">
                <div className="flex items-center justify-center gap-2 mb-1">
                  <Cpu className="w-4 h-4 text-zinc-900 dark:text-zinc-100" />
                  <h4 className="font-semibold text-xs text-zinc-900 dark:text-zinc-100">Outbound Validate</h4>
                </div>
                <p className="text-[11px] text-zinc-500 dark:text-zinc-400">Re-identify & check</p>
                <div className="hidden md:block absolute top-1/2 -left-6 w-6 h-[1px] bg-zinc-300 dark:bg-zinc-700" />
                <div className="hidden md:block absolute top-1/2 -right-6 w-6 h-[1px] bg-zinc-300 dark:bg-zinc-700" />
              </div>
            </div>

            {/* Stage 3: Cloud LLM */}
            <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-6 text-center shadow-sm">
              <div className="w-10 h-10 rounded-md bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center mx-auto mb-3">
                <Cloud className="w-5 h-5 text-zinc-700 dark:text-zinc-300" />
              </div>
              <h4 className="font-semibold text-sm text-zinc-900 dark:text-zinc-100 mb-1">Cloud LLM</h4>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">OpenAI / Anthropic</p>
            </div>

          </div>
        </div>
      </section>

      {/* Enterprise Features Grid */}
      <section className="py-20 px-6 relative z-10">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100 mb-2">Enterprise-grade by default</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <Link
                  key={feature.title}
                  to="/docs/overview"
                  className="group p-6 rounded-lg border border-zinc-200 dark:border-zinc-800 hover:border-zinc-400 dark:hover:border-zinc-700 bg-white dark:bg-zinc-900 transition-all shadow-sm flex flex-col justify-between"
                >
                  <div>
                    <div className="w-9 h-9 rounded-md bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center mb-4">
                      <Icon className="w-4 h-4 text-zinc-900 dark:text-zinc-100" />
                    </div>
                    <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 mb-1.5 tracking-tight">
                      {feature.title}
                    </h3>
                    <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed mb-6">
                      {feature.description}
                    </p>
                  </div>

                  <div className="flex items-center gap-1 text-xs font-medium text-zinc-900 dark:text-zinc-100 group-hover:underline">
                    Explore docs
                    <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-1" />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* Pricing Section */}
      <section className="py-20 px-6 border-t border-zinc-200 dark:border-zinc-800/80 bg-zinc-50/50 dark:bg-zinc-900/30 relative z-10">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100 mb-2">Simple, transparent pricing</h2>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">Scale securely with predictable costs.</p>
          </div>

          <div className="grid md:grid-cols-2 gap-6 max-w-4xl mx-auto">
            {PRICING.map((tier) => (
              <div
                key={tier.name}
                className={`relative flex flex-col p-8 rounded-lg border ${tier.highlight
                  ? 'border-zinc-900 dark:border-zinc-100 bg-white dark:bg-zinc-900 shadow-lg'
                  : 'border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-sm'
                  }`}
              >
                {tier.highlight && (
                  <div className="absolute -top-3 left-6 px-2.5 py-0.5 bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-950 text-[10px] font-semibold uppercase tracking-wider rounded">
                    Recommended
                  </div>
                )}
                <div className="mb-6">
                  <h3 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100 mb-1">{tier.name}</h3>
                  <div className="flex items-baseline gap-1 mb-2">
                    <span className="text-3xl sm:text-4xl font-bold text-zinc-900 dark:text-zinc-100 tracking-tight">{tier.price}</span>
                    {tier.period && <span className="text-xs text-zinc-500 dark:text-zinc-400 font-mono">{tier.period}</span>}
                  </div>
                  <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed">{tier.description}</p>
                </div>

                <ul className="flex-1 space-y-3 mb-8">
                  {tier.features.map((feature, i) => (
                    <li key={i} className="flex items-start gap-2.5 text-xs text-zinc-600 dark:text-zinc-400">
                      <CheckCircle2 className="w-4 h-4 shrink-0 text-zinc-900 dark:text-zinc-100" />
                      <span className="leading-tight">{feature}</span>
                    </li>
                  ))}
                </ul>

                <button
                  className={tier.highlight ? 'dev-btn-primary w-full' : 'dev-btn-secondary w-full'}
                >
                  {tier.cta}
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-zinc-200 dark:border-zinc-800/80 px-6 py-10 bg-white dark:bg-zinc-950 relative z-10">
        <div className="max-w-5xl mx-auto flex flex-col sm:flex-row justify-between items-center gap-6 text-xs text-zinc-500 dark:text-zinc-400">
          <div className="flex items-center gap-2">
            <div className="w-5 h-5 rounded bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-950 flex items-center justify-center text-[10px] font-mono font-bold">
              E
            </div>
            <span>© 2026 EnorAI Inc. All rights reserved.</span>
          </div>
          <div className="flex flex-wrap justify-center gap-6 text-xs font-medium">
            <Link to="/docs/overview" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">Documentation</Link>
            <Link to="/privacy" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">Privacy Policy</Link>
            <Link to="/terms" className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">Terms of Service</Link>
            <div className="flex items-center gap-1.5 hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors cursor-pointer">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
              All systems operational
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}

