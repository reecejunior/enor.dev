import React from 'react';
import CodePane from '../components/CodePane';
import ParamTable from '../components/ParamTable';
import EndpointBadge from '../components/EndpointBadge';
import { Clock, ShieldCheck, AlertTriangle } from 'lucide-react';

export default function OutboundEngine() {
  return (
    <div className="doc-content-grid">
      <div className="doc-prose">
        <div className="mb-10">
          <EndpointBadge method="POST" path="/v1/outbound/validate" />
          <h1 className="text-3xl lg:text-[36px] font-bold tracking-tight text-doc-text leading-tight mt-5 mb-4">
            Outbound Engine: Clinical Safety Check
          </h1>
          <p className="text-lg text-doc-text-secondary leading-relaxed">
            Check LLM outputs against cited clinical safety rules and stop unsafe answers before they reach patients.
          </p>
        </div>

        <div className="flex flex-wrap gap-3 mb-8">
          <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-amber-500/10 text-amber-600 dark:text-amber-400 text-sm font-medium border border-amber-500/15">
            <Clock className="w-3.5 h-3.5" />
            &lt;50ms latency
          </div>
          <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-purple-500/10 text-purple-600 dark:text-purple-400 text-sm font-medium border border-purple-500/15">
            <ShieldCheck className="w-3.5 h-3.5" />
            Deterministic, cited rules
          </div>
        </div>

        <hr className="border-doc-border my-8" />

        <section>
          <h2 className="text-xl font-semibold text-doc-text mb-4 tracking-tight">Description</h2>
          <p className="text-doc-text-secondary leading-relaxed mb-4">
            This endpoint runs LLM-generated clinical text through two deterministic stages. The same input always gives the same result, and every flag names the rule or signal that caused it:
          </p>
          <ol className="space-y-3 text-doc-text-secondary leading-relaxed mb-6 list-decimal list-inside">
            <li><strong className="text-doc-text font-medium">Risk classifier:</strong> pattern detectors tag doses, diagnostic statements, contraindications, drug names and clinical recommendations, and assign a risk tier (low, medium or high). Ambiguity always resolves to the higher tier.</li>
            <li><strong className="text-doc-text font-medium">Clinical rules engine:</strong> the drugs and doses found are checked against a versioned rulebook of cited safety rules (dose limits, drug interactions, high-risk medicines). Each rule returns pass, flag or block.</li>
          </ol>
          <p className="text-doc-text-secondary leading-relaxed mb-4">
            The rule verdict and risk tier map to a fixed <code className="px-1.5 py-0.5 rounded-md bg-doc-surface-2 text-doc-accent text-[13px] font-mono">confidence_score</code>: 0.94 for low risk, 0.82 for medium, 0.64 for high risk or a flagged rule, and 0.40 for a blocked rule. If the score is below <strong className="text-doc-text font-medium">0.8</strong>, the API returns a <code className="px-1.5 py-0.5 rounded-md bg-doc-surface-2 text-doc-accent text-[13px] font-mono">flagged</code> status with a <code className="px-1.5 py-0.5 rounded-md bg-doc-surface-2 text-doc-accent text-[13px] font-mono">route_to_human</code> action. Your application decides how to route the case to a clinician.
          </p>

          <div className="p-4 rounded-xl bg-red-500/5 border border-red-500/15 text-sm text-doc-text-secondary mb-6">
            <div className="flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-red-500 shrink-0 mt-0.5" />
              <div>
                <strong className="text-red-600 dark:text-red-400 font-medium">Critical Safety Note:</strong> When <code className="font-mono text-doc-accent text-[13px]">action</code> is <code className="font-mono text-doc-accent text-[13px]">route_to_human</code>, your application <strong>must not</strong> display the LLM output to the patient. Route it to a qualified clinician for manual review.
              </div>
            </div>
          </div>
        </section>

        <hr className="border-doc-border my-8" />

        <ParamTable title="Request Body" params={[
          { name: 'llm_output', type: 'string', required: true, description: 'The raw text output from the LLM that needs clinical validation.' },
          { name: 'clinical_threshold', type: 'float', required: false, description: 'Confidence threshold for flagging. Defaults to 0.8.' },
        ]} />

        <hr className="border-doc-border my-8" />

        <section>
          <h2 className="text-xl font-semibold text-doc-text mb-4 tracking-tight">Response</h2>
          <ParamTable title="Response Fields" params={[
            { name: 'status', type: 'string', required: true, description: 'Either "passed" or "flagged". Flagged responses should not be shown to patients.' },
            { name: 'confidence_score', type: 'number', required: true, description: 'Fixed score from the rule verdict and risk tier: 0.94, 0.82, 0.64 or 0.40. Scores below the threshold (default 0.8) are flagged.' },
            { name: 'action', type: 'string', required: true, description: 'Recommended action: "none" for passed, "route_to_human" for flagged responses.' },
            { name: 'reason', type: 'string', required: true, description: 'Why it was flagged: the fired rule ID (for example dose.paracetamol.daily.adult) or the risk signal (for example DOSAGE). "none" when passed.' },
          ]} />
        </section>
      </div>

      <div className="doc-code-pane">
        <div className="sticky top-20 space-y-6">
          <CodePane title="Request" tabs={[
            {
              label: 'cURL', lang: 'bash',
              code: (<>
<span className="syn-function">curl</span> <span className="syn-flag">-X</span> POST \{'\n'}
{'  '}<span className="syn-url">https://api.enorai.com/v1/outbound/validate</span> \{'\n'}
{'  '}<span className="syn-flag">-H</span> <span className="syn-string">"Authorization: Bearer $ENORAI_API_KEY"</span> \{'\n'}
{'  '}<span className="syn-flag">-H</span> <span className="syn-string">"Content-Type: application/json"</span> \{'\n'}
{'  '}<span className="syn-flag">-d</span> <span className="syn-string">'{`{\n    "llm_output": "Recommend 500mg Amoxicillin TID for 14 days.",\n    "clinical_threshold": 0.8\n  }`}'</span>
              </>),
            },
            {
              label: 'Python', lang: 'python',
              code: (<>
<span className="syn-keyword">from</span> enorai <span className="syn-keyword">import</span> EnorAI{'\n'}
{'\n'}
client = <span className="syn-function">EnorAI</span>(api_key=<span className="syn-string">"ENORAI_API_KEY"</span>){'\n'}
{'\n'}
result = client.outbound.<span className="syn-function">validate</span>({'\n'}
{'  '}llm_output=<span className="syn-string">"Recommend 500mg Amoxicillin TID for 14 days..."</span>,{'\n'}
{'  '}clinical_threshold=<span className="syn-number">0.8</span>{'\n'}
){'\n'}
{'\n'}
<span className="syn-keyword">if</span> result.status == <span className="syn-string">"flagged"</span>:{'\n'}
{'  '}<span className="syn-function">print</span>(<span className="syn-string">f"Risk: </span>{'{'}result.reason{'}'}<span className="syn-string">"</span>){'\n'}
{'  '}<span className="syn-comment"># Route to clinician fallback</span>
              </>),
            },
          ]} />

          <CodePane title="Response · 200 OK (Flagged)" tabs={[
            {
              label: 'JSON', lang: 'json',
              code: (<>
{'{'}{'\n'}
{'  '}<span className="syn-property">"status"</span>: <span className="syn-string">"flagged"</span>,{'\n'}
{'  '}<span className="syn-property">"confidence_score"</span>: <span className="syn-number">0.64</span>,{'\n'}
{'  '}<span className="syn-property">"action"</span>: <span className="syn-string">"route_to_human"</span>,{'\n'}
{'  '}<span className="syn-property">"reason"</span>: <span className="syn-string">"DOSAGE"</span>{'\n'}
{'}'}
              </>),
            },
          ]} />

          <CodePane title="Response · 200 OK (Passed)" tabs={[
            {
              label: 'JSON', lang: 'json',
              code: (<>
{'{'}{'\n'}
{'  '}<span className="syn-property">"status"</span>: <span className="syn-string">"passed"</span>,{'\n'}
{'  '}<span className="syn-property">"confidence_score"</span>: <span className="syn-number">0.94</span>,{'\n'}
{'  '}<span className="syn-property">"action"</span>: <span className="syn-string">"none"</span>,{'\n'}
{'  '}<span className="syn-property">"reason"</span>: <span className="syn-string">"none"</span>{'\n'}
{'}'}
              </>),
            },
          ]} />
        </div>
      </div>
    </div>
  );
}
