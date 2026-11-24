import { Canvas } from '@react-three/fiber'
import { OrbitControls, Sky } from '@react-three/drei'
import { useSimulation } from '../store'
import { Persona } from './Persona'
import { MapModel } from './MapModel'

export function World() {
  const { phase, personas, status, round, maxRounds, error, scenario } = useSimulation()

  return (
    <div className="world">
      <Canvas shadows camera={{ position: [60, 52, 60], fov: 45, far: 600 }}>
        <Sky sunPosition={[40, 60, 30]} />
        <ambientLight intensity={0.7} />
        {/* Map berukuran sekitar 100 x 90, jadi kotak bayangan matahari dilebarkan menutupi seluruh pulau */}
        <directionalLight
          position={[40, 70, 30]}
          intensity={1.8}
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-65}
          shadow-camera-right={65}
          shadow-camera-top={65}
          shadow-camera-bottom={-65}
          shadow-camera-near={1}
          shadow-camera-far={220}
          shadow-bias={-0.0004}
        />
        <MapModel />
        {personas.map((p) => (
          <Persona key={p.id} persona={p} />
        ))}
        {/* US-07: kamera god mode, dibatasi agar tidak masuk ke bawah tanah */}
        <OrbitControls maxPolarAngle={Math.PI / 2.2} minDistance={5} maxDistance={130} />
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
