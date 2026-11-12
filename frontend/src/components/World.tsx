import { Canvas } from '@react-three/fiber'
import { OrbitControls, Sky } from '@react-three/drei'
import { useSimulation } from '../store'
import { Persona } from './Persona'

export function World() {
  const { phase, personas, status, round, maxRounds, error, scenario } = useSimulation()

  return (
    <div className="world">
      <Canvas shadows camera={{ position: [12, 12, 12], fov: 50 }}>
        <Sky sunPosition={[10, 20, 10]} />
        <ambientLight intensity={0.5} />
        <directionalLight position={[10, 20, 10]} intensity={1.2} castShadow />
        <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
          <planeGeometry args={[60, 60]} />
          <meshStandardMaterial color="#7fa36b" />
        </mesh>
        {personas.map((p) => (
          <Persona key={p.id} persona={p} />
        ))}
        {/* US-07: kamera god mode, dibatasi agar tidak masuk ke bawah tanah */}
        <OrbitControls maxPolarAngle={Math.PI / 2.2} minDistance={5} maxDistance={50} />
      </Canvas>
      {phase === 'world' && (
        <div className="hud">
          <div className="scenario">{scenario}</div>
          <div>{round > 0 ? `Ronde ${round} dari ${maxRounds}` : status}</div>
          {error && <div className="error">{error}</div>}
        </div>
      )}
    </div>
  )
}
