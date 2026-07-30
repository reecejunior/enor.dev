import { useEffect, useState } from 'react';
import { useParams, Link, useNavigate, useLocation } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import { KanbanSquare, Database, LogOut, Key, Copy, Check, Radio, Trash2, ArrowLeft, AlertTriangle, Sparkles, AlertCircle } from 'lucide-react';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL as string;
const DEMO_KEYS_KEY = (projectId: string) => `enor_demo_keys_${projectId}`;

interface ApiKey {
    id: string; name: string; prefix: string; lastFour: string;
    revokedAt: string | null; lastUsedAt: string | null; createdAt: string;
}

function generateDemoKey(): { raw: string; prefix: string; lastFour: string } {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    const body = Array.from({ length: 40 }, () => chars[Math.floor(Math.random() * chars.length)]).join('');
    const raw = `enor_live_${body}`;
    return { raw, prefix: 'enor_live', lastFour: body.slice(-4) };
}

function Sidenav({ onSignOut, isDemo }: { onSignOut: () => void; isDemo: boolean }) {
    const links = [
        { to: '/dashboard', label: 'Projects', icon: <KanbanSquare className="w-4 h-4" /> },
        { to: '/docs/overview', label: 'Docs', icon: <Database className="w-4 h-4 text-emerald-500" /> },
    ];
    return (
        <aside className="w-60 min-h-screen border-r border-zinc-200 dark:border-zinc-800/80 bg-white dark:bg-zinc-950 flex flex-col py-6 sticky top-0 h-screen box-border z-20 font-sans">
            <div className="px-6 mb-8">
                <Link to="/" className="no-underline flex items-center gap-2 group">
                    <div className="w-7 h-7 rounded bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-950 flex items-center justify-center font-bold text-xs font-mono">
                        E
                    </div>
                    <span className="font-bold text-base text-zinc-900 dark:text-zinc-100 tracking-tight">EnorAI</span>
                </Link>
            </div>

            {isDemo && (
                <div className="mx-3 mb-4 px-3 py-2 rounded-lg bg-indigo-500/10 border border-indigo-400/20 flex items-center gap-2">
                    <Sparkles className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
                    <span className="text-[11px] text-indigo-600 dark:text-indigo-400 font-medium">Demo Mode</span>
                </div>
            )}

            <nav className="flex-1 flex flex-col gap-1 px-3">
                {links.map(({ to, label, icon }) => (
                    <Link key={to} to={to} className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium no-underline transition-colors text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-50 dark:hover:bg-zinc-900/50">
                        <span>{icon}</span>
                        {label}
                    </Link>
                ))}
            </nav>

            <div className="px-3 border-t border-zinc-200 dark:border-zinc-800/80 pt-4">
                <button onClick={onSignOut} className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium text-zinc-600 dark:text-zinc-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30 transition-colors cursor-pointer text-left">
                    <LogOut className="w-4 h-4" />
                    {isDemo ? 'Exit Demo' : 'Sign out'}
                </button>
            </div>
        </aside>
    );
}

export default function ProjectDetailsPage() {
    const { id } = useParams();
    const navigate = useNavigate();
    const location = useLocation();
    const [projectName, setProjectName] = useState((location.state as any)?.projectName || 'Project Details');
    const [keys, setKeys] = useState<ApiKey[]>([]);
    const [newKeyName, setNewKeyName] = useState('');
    const [rawKey, setRawKey] = useState<string | null>(null);
    const [copied, setCopied] = useState(false);
    const [jwt, setJwt] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const [creating, setCreating] = useState(false);
    const [isDemo, setIsDemo] = useState((location.state as any)?.isDemo ?? false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        supabase.auth.getSession().then(({ data: { session } }) => {
            if (session) {
                setJwt(session.access_token);
                setIsDemo(false);
                fetchProjectName(session.access_token);
                fetchKeys(session.access_token);
            } else {
                setIsDemo(true);
                // Load demo keys from localStorage
                const stored = localStorage.getItem(DEMO_KEYS_KEY(id!));
                setKeys(stored ? JSON.parse(stored) : []);
                setLoading(false);
            }
        }).catch(() => {
            setIsDemo(true);
            const stored = localStorage.getItem(DEMO_KEYS_KEY(id!));
            setKeys(stored ? JSON.parse(stored) : []);
            setLoading(false);
        });
    }, [id, navigate]);

    const fetchProjectName = async (token: string) => {
        try {
            const res = await fetch(`${BACKEND_URL}/api/v1/projects`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) {
                const list = await res.json();
                const found = list.find((p: any) => p.id === id);
                if (found) setProjectName(found.name);
            }
        } catch (e) { console.error(e); }
    };

    const fetchKeys = async (token: string) => {
        try {
            const res = await fetch(`${BACKEND_URL}/api/v1/keys?projectId=${id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) setKeys(await res.json());
        } catch (e) { console.warn('Backend unavailable.'); } finally { setLoading(false); }
    };

    const handleCreateKey = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!newKeyName.trim()) return;
        setCreating(true);
        setError(null);

        if (isDemo) {
            const { raw, prefix, lastFour } = generateDemoKey();
            const newKey: ApiKey = {
                id: `demo-key-${Date.now()}`,
                name: newKeyName.trim(),
                prefix,
                lastFour,
                revokedAt: null,
                lastUsedAt: null,
                createdAt: new Date().toISOString(),
            };
            const updated = [newKey, ...keys];
            setKeys(updated);
            localStorage.setItem(DEMO_KEYS_KEY(id!), JSON.stringify(updated));
            setRawKey(raw);
            setNewKeyName('');
            setCreating(false);
            return;
        }

        try {
            const res = await fetch(`${BACKEND_URL}/api/v1/keys/create`, {
                method: 'POST',
                headers: { Authorization: `Bearer ${jwt}`, 'Content-Type': 'application/json' },
                body: JSON.stringify({ projectId: id, name: newKeyName.trim(), scopes: ['clinical:read'] }),
            });
            if (res.ok) {
                const data = await res.json();
                setRawKey(data.rawKey);
                fetchKeys(jwt!);
                setNewKeyName('');
            } else {
                const errData = await res.json().catch(() => ({}));
                setError(errData.error || `Failed to create API key (HTTP ${res.status})`);
            }
        } catch (err: any) {
            setError(err?.message || 'Failed to connect to backend server');
        } finally { setCreating(false); }
    };

    const handleRevoke = async (keyId: string) => {
        if (!confirm('Revoke this key? Any service using it will immediately fail.')) return;
        setError(null);

        if (isDemo) {
            const updated = keys.map(k => k.id === keyId ? { ...k, revokedAt: new Date().toISOString() } : k);
            setKeys(updated);
            localStorage.setItem(DEMO_KEYS_KEY(id!), JSON.stringify(updated));
            return;
        }

        if (!jwt) return;
        try {
            const res = await fetch(`${BACKEND_URL}/api/v1/keys/${keyId}`, {
                method: 'DELETE', headers: { Authorization: `Bearer ${jwt}` },
            });
            if (res.ok) {
                fetchKeys(jwt);
            } else {
                const errData = await res.json().catch(() => ({}));
                setError(errData.error || `Failed to revoke key (HTTP ${res.status})`);
            }
        } catch (err: any) {
            setError(err?.message || 'Failed to revoke key');
        }
    };

    const copyKey = () => {
        if (rawKey) {
            navigator.clipboard.writeText(rawKey);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        }
    };

    const handleSignOut = async () => {
        if (isDemo) { navigate('/login'); return; }
        await supabase.auth.signOut();
        navigate('/login');
    };

    if (loading) return (
        <div className="flex h-screen items-center justify-center bg-white dark:bg-zinc-950">
            <div className="w-7 h-7 border-2 border-zinc-300 dark:border-zinc-700 border-t-zinc-900 dark:border-t-zinc-100 rounded-full animate-spin" />
        </div>
    );

    return (
        <div className="flex min-h-screen bg-white dark:bg-zinc-950 text-zinc-900 dark:text-zinc-100 relative overflow-hidden font-sans dev-ambient-spotlight">
            {/* Background Dot & Grid Pattern */}
            <div className="absolute inset-0 bg-grid-pattern opacity-40 dark:opacity-20 pointer-events-none radial-mask-center" />

            <Sidenav onSignOut={handleSignOut} isDemo={isDemo} />

            <main className="flex-1 py-10 px-8 overflow-y-auto z-10 relative">
                {/* Back Link */}
                <Link to="/dashboard" className="inline-flex items-center gap-1.5 text-xs text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100 font-medium no-underline mb-5 transition-colors">
                    <ArrowLeft className="w-3.5 h-3.5" /> Back to projects
                </Link>

                {/* Header Section */}
                <div className="mb-8">
                    <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100 mb-1">
                        {projectName}
                    </h1>
                    <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 max-w-2xl">
                        Generate and manage access keys for this project. Keep keys secure.
                    </p>
                </div>

                {error && (
                    <div className="mb-6 p-4 rounded-lg bg-red-500/10 border border-red-500/20 text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
                        <AlertCircle className="w-4 h-4 shrink-0" />
                        <span>{error}</span>
                    </div>
                )}

                {/* Warning Banner / New Key Reveal */}
                {rawKey && (
                    <div className="mb-6 p-5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-zinc-900 dark:text-zinc-100 select-none">
                        <div className="flex items-start gap-3">
                            <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
                            <div className="flex-1">
                                <h3 className="text-xs font-bold text-amber-700 dark:text-amber-400 mb-1">Make sure to copy your API key now</h3>
                                <p className="text-xs text-amber-600 dark:text-amber-500 mb-3 leading-relaxed">
                                    For security, we cannot show this key again. If you lose it, you will need to revoke it and generate a new one.
                                </p>

                                <div className="flex items-center gap-2 max-w-xl">
                                    <div className="flex-1 px-3 py-2 rounded bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 font-mono text-xs text-zinc-900 dark:text-zinc-100 overflow-x-auto truncate select-all">
                                        {rawKey}
                                    </div>
                                    <button
                                        onClick={copyKey}
                                        className="dev-btn-secondary py-2 text-xs"
                                    >
                                        {copied ? (
                                            <><Check className="w-3.5 h-3.5 text-emerald-500" /> Copied!</>
                                        ) : (
                                            <><Copy className="w-3.5 h-3.5" /> Copy</>
                                        )}
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                )}

                {/* Main Grid */}
                <div className="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-6">
                    {/* Keys Table Column */}
                    <div>
                        <div className="border border-zinc-200 dark:border-zinc-800 rounded-lg bg-white dark:bg-zinc-900 overflow-hidden shadow-sm">
                            <div className="px-5 py-4 border-b border-zinc-200 dark:border-zinc-800 flex items-center justify-between">
                                <h3 className="font-semibold text-xs text-zinc-900 dark:text-zinc-100 uppercase tracking-wider">API Keys</h3>
                                <span className="text-[11px] text-zinc-600 dark:text-zinc-400 bg-zinc-100 dark:bg-zinc-800 px-2 py-0.5 rounded font-mono">
                                    {keys.length} Total
                                </span>
                            </div>

                            {keys.length === 0 ? (
                                <div className="py-16 text-center text-zinc-500 dark:text-zinc-400">
                                    <div className="inline-flex items-center justify-center w-10 h-10 rounded-md bg-zinc-100 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 mb-3 text-zinc-400">
                                        <Key className="w-4 h-4" />
                                    </div>
                                    <p className="font-semibold text-sm text-zinc-900 dark:text-zinc-100 mb-1">No API keys</p>
                                    <p className="text-xs text-zinc-500 dark:text-zinc-400">
                                        Create an API key on the right to start authenticating requests.
                                    </p>
                                </div>
                            ) : (
                                <div className="overflow-x-auto">
                                    <table className="w-full border-collapse text-left text-xs">
                                        <thead>
                                            <tr className="border-b border-zinc-200 dark:border-zinc-800 text-zinc-500 dark:text-zinc-400 uppercase font-mono">
                                                <th className="px-5 py-3 font-semibold">Name</th>
                                                <th className="px-5 py-3 font-semibold">Key Signature</th>
                                                <th className="px-5 py-3 font-semibold">Status</th>
                                                <th className="px-5 py-3 font-semibold">Created</th>
                                                <th className="px-5 py-3 text-right font-semibold">Actions</th>
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800/60">
                                            {keys.map((k) => (
                                                <tr key={k.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-800/30 transition-colors">
                                                    <td className="px-5 py-3.5 font-semibold text-zinc-900 dark:text-zinc-100">{k.name}</td>
                                                    <td className="px-5 py-3.5 font-mono text-[11px] text-zinc-600 dark:text-zinc-400">
                                                        <span className="bg-zinc-100 dark:bg-zinc-800 px-2 py-0.5 rounded border border-zinc-200 dark:border-zinc-700">
                                                            {k.prefix}...{k.lastFour}
                                                        </span>
                                                    </td>
                                                    <td className="px-5 py-3.5">
                                                        {k.revokedAt ? (
                                                            <span className="inline-flex items-center gap-1 text-[11px] font-medium text-red-600 dark:text-red-400">
                                                                <Radio className="w-3 h-3" /> Revoked
                                                            </span>
                                                        ) : (
                                                            <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                                                                <Radio className="w-3 h-3" /> Active
                                                            </span>
                                                        )}
                                                    </td>
                                                    <td className="px-5 py-3.5 text-zinc-500 dark:text-zinc-400">
                                                        {new Date(k.createdAt).toLocaleDateString()}
                                                    </td>
                                                    <td className="px-5 py-3.5 text-right">
                                                        {!k.revokedAt && (
                                                            <button
                                                                onClick={() => handleRevoke(k.id)}
                                                                className="p-1.5 rounded hover:bg-red-50 dark:hover:bg-red-950/40 text-zinc-400 hover:text-red-600 dark:hover:text-red-400 transition-colors cursor-pointer"
                                                                title="Revoke Key"
                                                            >
                                                                <Trash2 className="w-3.5 h-3.5" />
                                                            </button>
                                                        )}
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Create Key Card Form */}
                    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-6 h-fit shadow-sm">
                        <h2 className="font-bold text-sm mb-1 text-zinc-900 dark:text-zinc-100 tracking-tight">Create API Key</h2>
                        <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-5 leading-relaxed">
                            Generate a unique live key to authenticate your server calls.
                        </p>
                        <form onSubmit={handleCreateKey} className="flex flex-col gap-3">
                            <input
                                required
                                value={newKeyName}
                                onChange={e => setNewKeyName(e.target.value)}
                                placeholder="e.g. Production client key"
                                className="dev-input"
                            />
                            <button
                                type="submit"
                                disabled={!newKeyName || creating}
                                className="dev-btn-primary w-full justify-center disabled:opacity-50"
                            >
                                {creating ? 'Creating…' : '+ Create Key'}
                            </button>
                        </form>
                        {isDemo && (
                            <p className="text-[11px] text-zinc-400 dark:text-zinc-500 mt-3 leading-relaxed">
                                <Sparkles className="w-3 h-3 inline mr-1 text-indigo-400" />
                                Demo: keys are generated locally and stored in your browser.
                            </p>
                        )}
                    </div>
                </div>
            </main>
        </div>
    );
}
