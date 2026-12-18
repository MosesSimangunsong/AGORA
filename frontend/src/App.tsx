import { useSimulation } from './store'
import { ScenarioScreen } from './components/ScenarioScreen'
import { World } from './components/World'
import { ReportScreen } from './components/ReportScreen'
import { PersonaScreen } from './components/PersonaScreen'
import { resumePendingPlan } from './lib/engine'

// Skenario yang memindahkan map (scene plan) memuat ulang halaman; lanjutkan di sini, sekali per muat halaman.
resumePendingPlan()

// Dunia 3D selalu terpasang; chatbot dan laporan tampil sebagai lapisan di atasnya.
// Ini membuat transisi "respawn" mulus dan menghindari error saat Canvas dilepas.
export default function App() {
  const phase = useSimulation((s) => s.phase)
  return (
    <>
      <World />
      {(phase === 'chat' || phase === 'personas') && <ScenarioScreen />}
      {phase === 'personas' && <PersonaScreen />}
      {phase === 'report' && <ReportScreen />}
    </>
  )
}
