import { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import type { CompanyPreferences } from '../api';
import { putCompanyPreferences } from '../api';
import CompanyForm from '../components/CompanyForm';
export default function PreferencesPage({ value, onChange, onMessage }: { value: CompanyPreferences; onChange: (p: CompanyPreferences) => void; onMessage: (s: string) => void }) {
  const [saving, setSaving] = useState(false); const [dirty, setDirty] = useState(false);
  const save = async () => { setSaving(true); try { await putCompanyPreferences(value); setDirty(false); onMessage('Company preferences saved.'); } catch (e) { onMessage((e as Error).message); } finally { setSaving(false); } };
  useEffect(() => { if (!dirty) return; const timer = setTimeout(() => void save(), 500); return () => clearTimeout(timer); });
  return <div className="space-y-5"><div className="flex justify-between items-center"><p className="text-sm muted">Changes save automatically.</p><button className="btn btn-primary" onClick={() => void save()} disabled={saving}><Save size={15} />{saving ? 'Saving…' : dirty ? 'Save preferences' : 'Saved'}</button></div><CompanyForm value={value} onChange={p => { onChange(p); setDirty(true); }} /></div>;
}
