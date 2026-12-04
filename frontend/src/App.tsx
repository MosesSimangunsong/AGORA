import { useSimulation } from './store'
import { ScenarioScreen } from './components/ScenarioScreen'
import { World } from './components/World'
import { ReportScreen } from './components/ReportScreen'

// Dunia 3D selalu terpasang; chatbot dan laporan tampil sebagai lapisan di atasnya.
// Ini membuat transisi "respawn" mulus dan menghindari error saat Canvas dilepas.
export default function App() {
  const phase = useSimulation((s) => s.phase)
  return (
    <>
      <World />
      {phase === 'chat' && <ScenarioScreen />}
      {phase === 'report' && <ReportScreen />}
    </>
  )
}
