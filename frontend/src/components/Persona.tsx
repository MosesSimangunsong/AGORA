import { Html } from '@react-three/drei'
import { useSimulation } from '../store'
import type { Persona as PersonaType, Stance } from '../types'

const stanceColor: Record<Stance, string> = {
  setuju: '#2e9e5b',
  menolak: '#d64545',
  netral: '#8a8f98',
}

// Placeholder karakter: kapsul sederhana. Nanti diganti model 3D dari Meshy/Tripo.
export function Persona({ persona }: { persona: PersonaType }) {
  const line = useSimulation((s) => s.lastLine[persona.id])
  const [x, z] = persona.position

  return (
    <group position={[x, 0, z]}>
      <mesh position={[0, 0.9, 0]} castShadow>
        <capsuleGeometry args={[0.35, 1, 8, 16]} />
        <meshStandardMaterial color={line ? stanceColor[line.stance] : '#c9b79c'} />
      </mesh>
      <Html position={[0, 2.4, 0]} center distanceFactor={12}>
        <div className="persona-label">
          {line && <div className="bubble" style={{ borderColor: stanceColor[line.stance] }}>{line.text}</div>}
          <div className="name">
            {persona.name} · {persona.role}
          </div>
        </div>
      </Html>
    </group>
  )
}
