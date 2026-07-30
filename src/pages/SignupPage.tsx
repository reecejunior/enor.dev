import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import { Eye, EyeOff, ArrowRight, Loader2, AlertCircle, CheckCircle2, Sparkles } from 'lucide-react';

export default function SignupPage() {
    const navigate = useNavigate();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [success, setSuccess] = useState('');
    const [isFetchError, setIsFetchError] = useState(false);

    const handleSignup = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError('');
        setSuccess('');
        setIsFetchError(false);

        try {
            const { error } = await supabase.auth.signUp({ email, password });
            if (error) {
                if (error.message.toLowerCase().includes('fetch') || error.message.toLowerCase().includes('network')) {
                    setIsFetchError(true);
                    setError('Unable to reach auth server (Invalid Supabase domain). You can preview with Demo Mode below.');
                } else {
                    setError(error.message);
                }
            } else {
                setSuccess('Check your email to confirm your account, then sign in.');
                setTimeout(() => navigate('/login'), 3000);
            }
        } catch (err: any) {
            setIsFetchError(true);
            setError('Connection failed. Click "Explore Demo Dashboard" to preview without Supabase configuration.');
        } finally {
            setLoading(false);
        }
    };

    const handleDemoLogin = () => {
        navigate('/dashboard');
    };

    return (
        <div className="min-h-screen flex items-center justify-center px-4 bg-white dark:bg-zinc-950 text-zinc-900 dark:text-zinc-100 relative overflow-hidden font-sans dev-ambient-spotlight">
            {/* Background grid */}
            <div className="absolute inset-0 bg-grid-pattern opacity-40 dark:opacity-20 pointer-events-none radial-mask-center" />

            {/* Ambient background glow accents */}
            <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-indigo-500/10 dark:bg-indigo-500/15 rounded-full blur-3xl pointer-events-none" />

            {/* Form Card */}
            <div className="relative w-full max-w-sm bg-white/90 dark:bg-zinc-900/90 backdrop-blur-md border border-zinc-200 dark:border-zinc-800 rounded-xl shadow-xl p-8 z-10">
                <div className="mb-6 text-center">
                    <Link to="/" className="inline-flex items-center gap-2 mb-6 group">
                        <div className="w-7 h-7 rounded bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-950 flex items-center justify-center font-bold text-xs font-mono">
                            E
                        </div>
                        <span className="font-bold text-zinc-900 dark:text-zinc-100 text-base tracking-tight">EnorAI</span>
                    </Link>
                    <h1 className="text-xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100">Create your account</h1>
                    <p className="text-zinc-500 dark:text-zinc-400 text-xs mt-1">Get your API key in seconds</p>
                </div>

                {error && (
                    <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-600 dark:text-red-400 text-xs flex flex-col gap-2">
                        <div className="flex items-center gap-2">
                            <AlertCircle className="w-4 h-4 shrink-0" />
                            <span>{error}</span>
                        </div>
                        {isFetchError && (
                            <button
                                type="button"
                                onClick={handleDemoLogin}
                                className="mt-1 w-full py-1.5 px-3 rounded bg-indigo-600 text-white font-medium text-xs flex items-center justify-center gap-1.5 hover:bg-indigo-500 transition-colors"
                            >
                                <Sparkles className="w-3.5 h-3.5" /> Explore Demo Dashboard
                            </button>
                        )}
                    </div>
                )}
                {success && (
                    <div className="mb-4 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 shrink-0" />
                        <span>{success}</span>
                    </div>
                )}

                <form onSubmit={handleSignup} className="space-y-4">
                    <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">Email</label>
                        <input
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            required
                            placeholder="you@company.com"
                            className="dev-input"
                        />
                    </div>

                    <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">Password</label>
                        <div className="relative">
                            <input
                                type={showPassword ? 'text' : 'password'}
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                required
                                minLength={6}
                                placeholder="Min. 6 characters"
                                className="dev-input pr-10"
                            />
                            <button
                                type="button"
                                onClick={() => setShowPassword(!showPassword)}
                                className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200 transition-colors"
                            >
                                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                            </button>
                        </div>
                    </div>

                    <button
                        type="submit"
                        disabled={loading}
                        className="dev-btn-primary w-full justify-center"
                    >
                        {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <>Create account <ArrowRight className="w-4 h-4" /></>}
                    </button>
                </form>

                <div className="mt-4 pt-4 border-t border-zinc-100 dark:border-zinc-800/60 flex flex-col gap-2">
                    <button
                        type="button"
                        onClick={handleDemoLogin}
                        className="w-full py-2 px-3 rounded-lg border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-800/50 hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-700 dark:text-zinc-300 text-xs font-medium transition-colors flex items-center justify-center gap-1.5"
                    >
                        <Sparkles className="w-3.5 h-3.5 text-indigo-500" /> Continue as Demo User
                    </button>
                </div>

                <p className="text-center text-xs text-zinc-500 dark:text-zinc-400 mt-6">
                    Already have an account?{' '}
                    <Link to="/login" className="text-zinc-900 dark:text-zinc-100 font-semibold hover:underline">
                        Sign in
                    </Link>
                </p>
            </div>
        </div>
    );
}


