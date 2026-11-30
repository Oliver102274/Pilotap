import { useState } from 'react';
import { ArrowLeft, ArrowRight, Check, CheckCircle2 } from 'lucide-react';
import { putProfile, putCompanyPreferences, putGoals, getDemoProfile, type Profile, type CompanyPreferences, type Goals } from '../api';
import ProfileForm from '../components/ProfileForm';
import CareerForm from '../components/CareerForm';
import CompanyForm from '../components/CompanyForm';
import GoalsForm from '../components/GoalsForm';

const steps = ['Professional profile', 'Career interests', 'Company preferences', 'Application goals'];
export default function Onboarding({ profile, setProfile, companies, setCompanies, goals, setGoals, onComplete, initialStep = 0, standalone = false }: {
  profile: Profile; setProfile: (p: Profile) => void; companies: CompanyPreferences; setCompanies: (p: CompanyPreferences) => void; goals: Goals; setGoals: (g: Goals) => void; onComplete: () => void; initialStep?: number; standalone?: boolean;
}) {
  const [step, setStep] = useState(initialStep); const [saving, setSaving] = useState(false); const [error, setError] = useState(''); const [demoLoading, setDemoLoading] = useState(false);
  const demo = async () => { setDemoLoading(true); setError(''); try { setProfile({ ...(await getDemoProfile()), confirmed: false }); } catch (e) { setError((e as Error).message); } finally { setDemoLoading(false); } };
  const next = async () => {
    setSaving(true); setError('');
    try {
      if (step === 0) await putProfile({ ...profile, confirmed: true });
      if (step === 1) await putProfile({ ...profile, confirmed: true });
      if (step === 2) await putCompanyPreferences(companies);
      if (step === 3) { await putGoals(goals); await putProfile({ ...profile, confirmed: true }); onComplete(); }
      else setStep(s => s + 1);
    } catch (e) { setError((e as Error).message); } finally { setSaving(false); }
  };
  return <div className="max-w-6xl mx-auto space-y-6">
    {!standalone && <div><p className="text-indigo-400 text-xs font-bold tracking-widest uppercase mb-2">Welcome to ApplyPilot</p><h1 className="text-3xl font-bold">Set up your internship copilot</h1><p className="muted mt-2">Four quick steps. You can review and change everything later.</p></div>}
    <div className="grid grid-cols-4 gap-2">{steps.map((title, i) => <button key={title} disabled={i > step} onClick={() => setStep(i)} className={`text-left p-3 border-b-2 ${i === step ? 'border-indigo-500' : i < step ? 'border-blue-500/50' : 'border-slate-800'}`}><span className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-xs mb-2 ${i < step ? 'bg-blue-500' : i === step ? 'bg-indigo-500' : 'bg-slate-800'}`}>{i < step ? <Check size={13} /> : i + 1}</span><span className="block text-xs sm:text-sm font-medium">{title}</span></button>)}</div>
    <div className="card p-5 md:p-7">
      {step === 0 && <><div className="mb-6"><h2 className="section-title">Tell us about yourself</h2><p className="text-sm muted mt-1">Review, edit, then confirm to save this profile.</p></div><ProfileForm profile={profile} setProfile={p => setProfile({ ...p, confirmed: profile.confirmed })} onDemo={demo} demoLoading={demoLoading} /></>}
      {step === 1 && <><div className="mb-6"><h2 className="section-title">What are you looking for?</h2><p className="text-sm muted mt-1">These interests guide discovery and profile-match scoring.</p></div><CareerForm profile={profile} setProfile={setProfile} /></>}
      {step === 2 && <><div className="mb-6"><h2 className="section-title">Choose your companies</h2><p className="text-sm muted mt-1">Company preferences are used as one scoring signal, never as hiring odds.</p></div><CompanyForm value={companies} onChange={setCompanies} /></>}
      {step === 3 && <><div className="mb-6"><h2 className="section-title">Set a sustainable pace</h2><p className="text-sm muted mt-1">Your goals track real, manually confirmed applications.</p></div><GoalsForm goals={goals} onChange={setGoals} /></>}
    </div>
    {error && <div className="text-sm text-red-300 bg-red-950/30 border border-red-900 p-3 rounded-lg">{error}</div>}
    <div className="flex items-center justify-between"><button className="btn" disabled={step === 0 || saving} onClick={() => setStep(s => s - 1)}><ArrowLeft size={16} />Back</button><button className="btn btn-primary" disabled={saving} onClick={next}>{saving ? 'Saving…' : step === 0 ? <><CheckCircle2 size={16} />Review + edit + Confirm</> : step === 3 ? <>Finish & open dashboard<ArrowRight size={16} /></> : <>Save & continue<ArrowRight size={16} /></>}</button></div>
  </div>;
}
