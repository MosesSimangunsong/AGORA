import { useSimulation } from './store'
import { ScenarioScreen } from './components/ScenarioScreen'
import { World } from './components/World'
import { ReportScreen } from './components/ReportScreen'
import { PersonaScreen } from './components/PersonaScreen'
import { LogScreen } from './components/LogScreen'
import { Notices } from './components/Notices'
import { resumePendingPlan } from './lib/engine'
import { logRunFromUrl } from './lib/runLog'

// ?log=<id>: halaman log lengkap satu run, tanpa dunia 3D.
const LOG_RUN = logRunFromUrl()

// Skenario yang memindahkan map (scene plan) memuat ulang halaman; lanjutkan di sini, sekali per muat halaman.
if (LOG_RUN === null) resumePendingPlan()

// Dunia 3D selalu terpasang; chatbot dan laporan tampil sebagai lapisan di atasnya.
// Ini membuat transisi "respawn" mulus dan menghindari error saat Canvas dilepas.
export default function App() {
  const phase = useSimulation((s) => s.phase)
  if (LOG_RUN !== null) return <LogScreen runId={LOG_RUN} />
  return (
    <>
      <World />
      {(phase === 'chat' || phase === 'personas') && <ScenarioScreen />}
      {phase === 'personas' && <PersonaScreen />}
      {phase === 'report' && <ReportScreen />}
      <Notices />
    </>
  )
}
