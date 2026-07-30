import { useEffect, useState } from 'react';
import { supabase } from '../lib/supabase';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { LogOut, ChevronRight, BarChart3, Database, Key, KanbanSquare, Plus, Sparkles, AlertCircle } from 'lucide-react';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL as string;

interface Project { id: string; name: string; createdAt: string; }

// Demo-mode storage key
const DEMO_PROJECTS_KEY = 'enor_demo_projects';

function Sidenav({ onSignOut, isDemo }: { onSignOut: () => void; isDemo: boolean }) {
    const loc = useLocation();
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
                {links.map(({ to, label, icon }) => {
                    const active = loc.pathname === to || (to !== '/dashboard' && loc.pathname.startsWith(to));
                    return (
                        <Link key={to} to={to} className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium no-underline transition-colors ${active
                            ? 'text-zinc-900 dark:text-zinc-100 bg-zinc-100 dark:bg-zinc-900 font-semibold'
                            : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-50 dark:hover:bg-zinc-900/50'
                            }`}>
                            <span>{icon}</span>
                            {label}
                        </Link>
                    );
                })}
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

export default function DashboardPage() {
    const [projects, setProjects] = useState<Project[]>([]);
    const [newProjectName, setNewProjectName] = useState('');
    const [loading, setLoading] = useState(true);
    const [creating, setCreating] = useState(false);
    const [jwt, setJwt] = useState<string | null>(null);
    const [email, setEmail] = useState('');
    const [isDemo, setIsDemo] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const navigate = useNavigate();

    useEffect(() => {
        supabase.auth.getSession().then(({ data: { session } }) => {
            if (session) {
                setJwt(session.access_token);
                setEmail(session.user.email ?? '');
                fetchProjectsFromBackend(session.access_token);
            } else {
                // Enter demo mode — load from localStorage
                setIsDemo(true);
                setEmail('demo@enor.ai');
                const stored = localStorage.getItem(DEMO_PROJECTS_KEY);
                setProjects(stored ? JSON.parse(stored) : []);
                setLoading(false);
            }
        }).catch(() => {
            setIsDemo(true);
            setEmail('demo@enor.ai');
            const stored = localStorage.getItem(DEMO_PROJECTS_KEY);
            setProjects(stored ? JSON.parse(stored) : []);
            setLoading(false);
        });
    }, [navigate]);

    const fetchProjectsFromBackend = async (token: string) => {
        try {
            const res = await fetch(`${BACKEND_URL}/api/v1/projects`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) {
                setProjects(await res.json());
            } else {
                const errData = await res.json().catch(() => ({}));
                console.warn('Backend fetch projects error:', errData);
            }
        } catch (e) {
            console.warn('Backend unavailable, projects not loaded.');
        } finally { setLoading(false); }
    };

    const handleCreateProject = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!newProjectName.trim()) return;
        setCreating(true);
        setError(null);

        if (isDemo) {
            // Demo mode: create project locally
            const newProject: Project = {
                id: `demo-${Date.now()}`,
                name: newProjectName.trim(),
                createdAt: new Date().toISOString(),
            };
            const updated = [newProject, ...projects];
            setProjects(updated);
            localStorage.setItem(DEMO_PROJECTS_KEY, JSON.stringify(updated));
            setNewProjectName('');
            setCreating(false);
            return;
        }

        try {
            const res = await fetch(`${BACKEND_URL}/api/v1/projects`, {
                method: 'POST',
                headers: { Authorization: `Bearer ${jwt}`, 'Content-Type': 'application/json' },
                body: JSON.stringify({ name: newProjectName }),
            });
            if (res.ok) {
                const p = await res.json();
                setProjects(prev => [p, ...prev]);
                setNewProjectName('');
            } else {
                const errData = await res.json().catch(() => ({}));
                setError(errData.error || `Failed to create project (HTTP ${res.status})`);
            }
        } catch (err: any) {
            setError(err?.message || 'Failed to connect to backend server');
        } finally { setCreating(false); }
    };

    const handleSignOut = async () => {
        if (isDemo) {
            navigate('/login');
            return;
        }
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
                {/* Header Section */}
                <div className="mb-8">
                    <div className="flex items-center justify-between mb-2">
                        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100">
                            Projects
                        </h1>
                        <div className="flex items-center gap-2 px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 font-mono">
                            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                            {email}
                        </div>
                    </div>
                    <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 max-w-2xl">
                        Each project gets its own isolated API keys and usage metrics.
                    </p>
                </div>

                {error && (
                    <div className="mb-6 p-4 rounded-lg bg-red-500/10 border border-red-500/20 text-red-600 dark:text-red-400 text-xs flex items-center gap-2">
                        <AlertCircle className="w-4 h-4 shrink-0" />
                        <span>{error}</span>
                    </div>
                )}

                {/* Stats Grid */}
                <div className="grid grid-cols-3 gap-4 mb-8">
                    {[
                        { label: 'Total Projects', value: projects.length, icon: <KanbanSquare className="w-4 h-4 text-zinc-700 dark:text-zinc-300" /> },
                        { label: 'Active Keys', value: '—', icon: <Key className="w-4 h-4 text-zinc-700 dark:text-zinc-300" /> },
                        { label: 'API Calls (30d)', value: '—', icon: <BarChart3 className="w-4 h-4 text-zinc-700 dark:text-zinc-300" /> },
                    ].map((s) => (
                        <div
                            key={s.label}
                            className="p-5 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 flex items-center justify-between shadow-sm"
                        >
                            <div>
                                <div className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100 mb-1">{s.value}</div>
                                <div className="text-xs text-zinc-500 dark:text-zinc-400 font-medium">{s.label}</div>
                            </div>
                            <div className="w-9 h-9 rounded-md bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center border border-zinc-200 dark:border-zinc-700/50">
                                {s.icon}
                            </div>
                        </div>
                    ))}
                </div>

                {/* Dashboard Blocks */}
                <div className="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-6">
                    {/* Projects List Column */}
                    <div>
                        {projects.length === 0 ? (
                            <div className="py-16 px-6 text-center border border-dashed border-zinc-300 dark:border-zinc-800 rounded-lg bg-zinc-50/50 dark:bg-zinc-900/30">
                                <div className="inline-flex items-center justify-center w-10 h-10 rounded-md bg-zinc-100 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 mb-3 text-zinc-500">
                                    <Plus className="w-4 h-4" />
                                </div>
                                <p className="font-semibold text-sm text-zinc-900 dark:text-zinc-100 mb-1">No projects yet</p>
                                <p className="text-xs text-zinc-500 dark:text-zinc-400">
                                    Create one on the right to generate your first API key.
                                </p>
                            </div>
                        ) : (
                            <div className="flex flex-col gap-3">
                                {projects.map((proj) => (
                                    <Link
                                        key={proj.id}
                                        to={`/dashboard/projects/${proj.id}`}
                                        state={{ projectName: proj.name, isDemo }}
                                        className="flex justify-between items-center p-4 bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 hover:border-zinc-400 dark:hover:border-zinc-700 rounded-lg no-underline transition-all shadow-sm group"
                                    >
                                        <div className="flex items-center gap-3">
                                            <div className="w-2 h-2 rounded-full bg-zinc-400 dark:bg-zinc-600 group-hover:bg-zinc-900 dark:group-hover:bg-zinc-100 transition-colors" />
                                            <div>
                                                <div className="font-semibold text-sm text-zinc-900 dark:text-zinc-100 group-hover:underline">{proj.name}</div>
                                                <div className="font-mono text-[11px] text-zinc-500 dark:text-zinc-400 mt-0.5">{proj.id}</div>
                                            </div>
                                        </div>
                                        <div className="w-7 h-7 rounded bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-400 group-hover:text-zinc-900 dark:group-hover:text-zinc-100 transition-colors">
                                            <ChevronRight className="w-4 h-4" />
                                        </div>
                                    </Link>
                                ))}
                            </div>
                        )}
                    </div>

                    {/* New Project Card Form */}
                    <div className="bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-6 h-fit shadow-sm">
                        <h2 className="font-bold text-sm mb-1 text-zinc-900 dark:text-zinc-100 tracking-tight">New Project</h2>
                        <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-5 leading-relaxed">
                            A project groups your API keys together.
                        </p>
                        <form onSubmit={handleCreateProject} className="flex flex-col gap-3">
                            <input
                                required
                                value={newProjectName}
                                onChange={e => setNewProjectName(e.target.value)}
                                placeholder="e.g. City General Hospital"
                                className="dev-input"
                            />
                            <button
                                type="submit"
                                disabled={!newProjectName || creating}
                                className="dev-btn-primary w-full justify-center disabled:opacity-50"
                            >
                                {creating ? 'Creating…' : '+ Create Project'}
                            </button>
                        </form>
                        {isDemo && (
                            <p className="text-[11px] text-zinc-400 dark:text-zinc-500 mt-3 leading-relaxed">
                                <Sparkles className="w-3 h-3 inline mr-1 text-indigo-400" />
                                Demo: projects are saved locally in your browser.
                            </p>
                        )}
                    </div>
                </div>
            </main>
        </div>
    );
}
