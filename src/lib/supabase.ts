import { createClient } from '@supabase/supabase-js';

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL || 'https://cxbimnzyqonvlqpbkyvz.supabase.co';
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY || 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImN4Ymltbnp5cW9udmxxcGJreXZ6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTE1MTU0NzcsImV4cCI6MjA2NzA5MTQ3N30.dummy';

export const supabase = createClient(supabaseUrl, supabaseAnonKey);
