import type { CompanyPreferences } from '../api';
import { Chips, Toggle } from './UI';
const presets = ['Google', 'Microsoft', 'NVIDIA', 'Amazon', 'Apple', 'Meta', 'Tesla', 'Carnival', 'IBM', 'OpenAI'];
export default function CompanyForm({ value, onChange }: { value: CompanyPreferences; onChange: (value: CompanyPreferences) => void }) {
  return <div className="space-y-6"><div className="grid lg:grid-cols-3 gap-5">
    {([['dream_companies', 'Dream Companies', 'Best-fit brands get priority'], ['interest_companies', 'Companies of Interest', 'Companies you want to explore'], ['excluded_companies', 'Excluded Companies', 'Opportunities are clearly flagged']] as const).map(([key, title, description]) => <section className="card p-5 space-y-4" key={key}><div><h3 className="section-title">{title}</h3><p className="text-xs muted mt-1">{description}</p></div><Chips values={value[key]} onChange={items => onChange({ ...value, [key]: items })} presets={presets} placeholder="Add company" /></section>)}
  </div><div className="card p-5"><Toggle checked={value.allow_recommendations} onChange={allow_recommendations => onChange({ ...value, allow_recommendations })} label="Allow the agent to recommend companies outside my lists" /></div></div>;
}
