import { useEffect, useRef, useState, useCallback } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { Box, Text } from '@radix-ui/themes'
import { translations } from '../i18n'
import './ViewerPanel.css'

export default function ViewerPanel({
  allRigData,
  selectedPerson,
  onPersonSelect,
  jointRotations,
  jointRotationsByPerson,
  showJoints,
  showMeasurementLines,
  language,
  measurementsByPerson
}) {
  const mountRef = useRef(null)
  const sceneRef = useRef(null)
  const cameraRef = useRef(null)
  const rendererRef = useRef(null)
  const controlsRef = useRef(null)
  const personsRef = useRef([]) // Array of {mesh, bones, helpers} for each person
  const measurementGroupRef = useRef(null)
  const frameIdRef = useRef(null)
  const raycasterRef = useRef(null)
  const mouseRef = useRef(new THREE.Vector2())
  const [error, setError] = useState(null)
  const [isLoading, setIsLoading] = useState(false)

  const t = translations[language]

  // Initialize Three.js scene once
  useEffect(() => {
    if (!mountRef.current || sceneRef.current) return

    console.log('[Viewer] Initializing Three.js scene')

    try {
      const scene = new THREE.Scene()
      scene.background = new THREE.Color(0x0a0b0d)
      sceneRef.current = scene

      const width = mountRef.current.clientWidth
      const height = mountRef.current.clientHeight
      const camera = new THREE.PerspectiveCamera(50, width / height, 0.1, 100)
      camera.position.set(0, 1.5, 4)
      cameraRef.current = camera

      const renderer = new THREE.WebGLRenderer({ antialias: true })
      renderer.setSize(width, height)
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
      mountRef.current.appendChild(renderer.domElement)
      rendererRef.current = renderer

      const controls = new OrbitControls(camera, renderer.domElement)
      controls.target.set(0, 1, 0)
      controls.enableDamping = true
      controls.dampingFactor = 0.05
      controls.minDistance = 0.5
      controls.maxDistance = 15
      controls.update()
      controlsRef.current = controls

      // Raycaster for click detection
      raycasterRef.current = new THREE.Raycaster()

      // Lights
      const ambientLight = new THREE.AmbientLight(0xffffff, 0.6)
      scene.add(ambientLight)

      const dirLight1 = new THREE.DirectionalLight(0xffffff, 0.8)
      dirLight1.position.set(5, 10, 7)
      scene.add(dirLight1)

      const dirLight2 = new THREE.DirectionalLight(0x6b8cff, 0.3)
      dirLight2.position.set(-5, 5, -5)
      scene.add(dirLight2)

      // Grid
      const grid = new THREE.GridHelper(8, 40, 0x444444, 0x222222)
      scene.add(grid)

      // Mouse click handler - use ref to access latest onPersonSelect
      const handleClick = (event) => {
        if (!personsRef.current.length || !cameraRef.current) return

        const rect = renderer.domElement.getBoundingClientRect()
        mouseRef.current.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
        mouseRef.current.y = -((event.clientY - rect.top) / rect.height) * 2 + 1

        raycasterRef.current.setFromCamera(mouseRef.current, cameraRef.current)

        // Check intersection with all meshes
        const meshes = personsRef.current.map(p => p.mesh).filter(Boolean)
        const intersects = raycasterRef.current.intersectObjects(meshes, false)

        if (intersects.length > 0) {
          const clickedMesh = intersects[0].object
          const personIndex = personsRef.current.findIndex(p => p.mesh === clickedMesh)

          if (personIndex !== -1) {
            console.log('[Viewer] Clicked person:', personIndex)
            onPersonSelect(personIndex)
          }
        }
      }

      renderer.domElement.addEventListener('click', handleClick)

      // Animation loop
      const animate = () => {
        frameIdRef.current = requestAnimationFrame(animate)

        if (controlsRef.current) {
          controlsRef.current.update()
        }

        if (rendererRef.current && sceneRef.current && cameraRef.current) {
          rendererRef.current.render(sceneRef.current, cameraRef.current)
        }
      }
      animate()

      console.log('[Viewer] Scene initialized successfully')

      // Resize handler
      const handleResize = () => {
        if (!mountRef.current) return
        const width = mountRef.current.clientWidth
        const height = mountRef.current.clientHeight

        if (cameraRef.current) {
          cameraRef.current.aspect = width / height
          cameraRef.current.updateProjectionMatrix()
        }

        if (rendererRef.current) {
          rendererRef.current.setSize(width, height)
        }
      }
      window.addEventListener('resize', handleResize)

      return () => {
        console.log('[Viewer] Cleaning up scene...')
        window.removeEventListener('resize', handleResize)
        renderer.domElement.removeEventListener('click', handleClick)

        if (frameIdRef.current) {
          cancelAnimationFrame(frameIdRef.current)
          frameIdRef.current = null
        }

        if (controlsRef.current) {
          controlsRef.current.dispose()
          controlsRef.current = null
        }

        if (rendererRef.current && mountRef.current) {
          if (mountRef.current.contains(rendererRef.current.domElement)) {
            mountRef.current.removeChild(rendererRef.current.domElement)
          }
          rendererRef.current.dispose()
          rendererRef.current = null
        }

        // Clear refs
        sceneRef.current = null
        cameraRef.current = null
      }
    } catch (err) {
      console.error('[Viewer] Scene initialization error:', err)
      setError(`Failed to initialize viewer: ${err.message}`)
    }
  }, []) // Remove selectedPerson and onPersonSelect from dependencies

  // Load all persons
  useEffect(() => {
    if (!allRigData || !sceneRef.current) return

    console.log('[Viewer] Loading', allRigData.length, 'person(s)')
    setIsLoading(true)
    setError(null)

    try {
      const scene = sceneRef.current

      // Clear previous measurement visualization
      if (measurementGroupRef.current) {
        scene.remove(measurementGroupRef.current)
        measurementGroupRef.current.traverse(child => {
          if (child.geometry) child.geometry.dispose()
          if (child.material) {
            if (Array.isArray(child.material)) child.material.forEach(m => m.dispose())
            else child.material.dispose()
          }
        })
        measurementGroupRef.current = null
      }

      // Clear previous persons - with proper cleanup
      console.log('[Viewer] Clearing', personsRef.current.length, 'previous person(s)')
      personsRef.current.forEach((person, idx) => {
        console.log(`[Viewer] Cleaning up person ${idx}`)
        if (person.mesh) {
          scene.remove(person.mesh)
          if (person.mesh.geometry) {
            person.mesh.geometry.dispose()
          }
          if (person.mesh.material) {
            if (Array.isArray(person.mesh.material)) {
              person.mesh.material.forEach(mat => mat.dispose())
            } else {
              person.mesh.material.dispose()
            }
          }
          // Dispose skeleton
          if (person.mesh.skeleton) {
            person.mesh.skeleton.dispose()
          }
        }
        if (person.helpers) {
          scene.remove(person.helpers)
          person.helpers.traverse(child => {
            if (child.geometry) child.geometry.dispose()
            if (child.material) {
              if (Array.isArray(child.material)) {
                child.material.forEach(mat => mat.dispose())
              } else {
                child.material.dispose()
              }
            }
          })
        }
      })
      personsRef.current = []
      console.log('[Viewer] Cleanup complete')

      // First pass: collect all root translations to calculate center
      const rootTranslations = []
      allRigData.forEach((rigData) => {
        if (rigData.metadata && rigData.metadata.root_translation) {
          rootTranslations.push(rigData.metadata.root_translation)
        }
      })

      // Calculate center of all positions (for relative positioning)
      let centerX = 0, centerZ = 0
      if (rootTranslations.length > 0) {
        rootTranslations.forEach(rt => {
          centerX += rt[0]
          centerZ += rt[2]  // Use original Z before flipping
        })
        centerX /= rootTranslations.length
        centerZ /= rootTranslations.length
      }

      // Load each person
      allRigData.forEach((rigData, personIndex) => {
        const { mesh, skeleton: skel, metadata } = rigData

        console.log(`[Viewer] Loading person ${personIndex}, metadata:`, metadata)

        // Create geometry
        const geometry = new THREE.BufferGeometry()
        const vertices = new Float32Array(mesh.vertices.flat())
        const indices = new Uint32Array(mesh.faces.flat())
        const skinIndices = new Uint16Array(mesh.skinIndices.flat())
        const skinWeights = new Float32Array(mesh.skinWeights.flat())

        geometry.setAttribute('position', new THREE.BufferAttribute(vertices, 3))
        geometry.setIndex(new THREE.BufferAttribute(indices, 1))
        geometry.setAttribute('skinIndex', new THREE.BufferAttribute(skinIndices, 4))
        geometry.setAttribute('skinWeight', new THREE.BufferAttribute(skinWeights, 4))
        geometry.computeVertexNormals()

        // Create bones
        const bones = []
        skel.joint_names.forEach((name, idx) => {
          const bone = new THREE.Bone()
          bone.name = name
          bone.rotation.order = 'XYZ' // Set consistent rotation order
          const parentIdx = skel.parents[idx]
          const pos = skel.joint_positions[idx]

          if (parentIdx >= 0) {
            const parentPos = skel.joint_positions[parentIdx]
            bone.position.set(
              pos[0] - parentPos[0],
              pos[1] - parentPos[1],
              pos[2] - parentPos[2]
            )
          } else {
            bone.position.set(pos[0], pos[1], pos[2])
          }

          bones.push(bone)
        })

        // Build hierarchy
        bones.forEach((bone, idx) => {
          const parentIdx = skel.parents[idx]
          if (parentIdx >= 0) {
            bones[parentIdx].add(bone)
          }
        })

        // Helper to resolve head bone index even if not explicitly named "head"
        const resolveHeadBoneIndex = (neckIdx) => {
          if (neckIdx < 0) return -1
          const headNameCandidates = ['head', 'joint_113', 'joint_112', 'joint_111', 'nose']
          for (const candidate of headNameCandidates) {
            const idx = skel.joint_names.indexOf(candidate)
            if (idx >= 0) return idx
          }

          const faceKeywords = ['nose', 'eye', 'ear', 'joint_11', 'joint_12', 'jaw']
          const neckParent = skel.parents[neckIdx]

          // Head may share the same parent as the neck (sibling)
          if (neckParent >= 0) {
            for (let i = 0; i < skel.parents.length; i += 1) {
              if (skel.parents[i] === neckParent && i !== neckIdx) {
                const name = skel.joint_names[i]
                if (faceKeywords.some(keyword => name.includes(keyword))) {
                  return i
                }
              }
            }
          }

          // Head may be a child of the neck
          for (let i = 0; i < skel.parents.length; i += 1) {
            if (skel.parents[i] === neckIdx) {
              const name = skel.joint_names[i]
              if (faceKeywords.some(keyword => name.includes(keyword))) {
                return i
              }
            }
          }

          return -1
        }

        // Debug: Log neck and head bone hierarchy for this person
        // Note: personIndex is 0-based, but UI shows 1-based (Person 1, Person 2, etc.)
        const displayPersonNumber = personIndex + 1
        const neckBoneIdx = skel.joint_names.indexOf('neck')
        let headBoneIdx = skel.joint_names.indexOf('head')
        if (headBoneIdx < 0) {
          headBoneIdx = resolveHeadBoneIndex(neckBoneIdx)
        }

        console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Looking for 'neck', found at index: ${neckBoneIdx}`)
        console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Looking for 'head', found at index: ${headBoneIdx}`)
        console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Total joints: ${skel.joint_names.length}`)
        console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Sample joint names:`, skel.joint_names.slice(0, 10))

        if (neckBoneIdx >= 0) {
          const neckBone = bones[neckBoneIdx]
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - ✓ Neck bone found at index ${neckBoneIdx}, name: ${neckBone.name}`)
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Neck parent: ${skel.parents[neckBoneIdx]} (${skel.parents[neckBoneIdx] >= 0 ? skel.joint_names[skel.parents[neckBoneIdx]] : 'root'})`)
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Neck children count: ${neckBone.children.length}`)
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Neck children:`, neckBone.children.map(c => c.name))
        } else {
          console.warn(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - ✗ 'neck' bone NOT found in joint_names!`)
        }

        if (headBoneIdx >= 0) {
          const headBone = bones[headBoneIdx]
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - ✓ Head bone resolved at index ${headBoneIdx}, name: ${headBone.name}`)
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Head parent: ${skel.parents[headBoneIdx]} (${skel.parents[headBoneIdx] >= 0 ? skel.joint_names[skel.parents[headBoneIdx]] : 'root'})`)
        } else {
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Unable to resolve a head bone (only neck will be controllable)`)
        }

        // Material (different color for selected)
        const isSelected = personIndex === selectedPerson
        const material = new THREE.MeshStandardMaterial({
          color: isSelected ? 0x4aefff : 0x4a9eff,
          metalness: 0.3,
          roughness: 0.4,
          side: THREE.DoubleSide,
          emissive: isSelected ? 0x002244 : 0x000000,
          emissiveIntensity: isSelected ? 0.3 : 0
        })

        // Create skinned mesh
        const skinnedMesh = new THREE.SkinnedMesh(geometry, material)
        const rootBones = bones.filter((_, idx) => skel.parents[idx] === -1)
        rootBones.forEach(root => skinnedMesh.add(root))

        const skeleton = new THREE.Skeleton(bones)
        skinnedMesh.bind(skeleton)
        skinnedMesh.userData.personIndex = personIndex

        // Apply root translation to position the person correctly in space
        // Keep relative positions but center them and place all on ground
        if (metadata && metadata.root_translation) {
          const rootTrans = metadata.root_translation

          // Calculate relative position from center (for X and Z)
          // Keep relative positions but center them around origin
          const relativeX = rootTrans[0] - centerX
          const relativeZ = rootTrans[2] - centerZ  // Use original Z before flipping

          // Set position: relative X/Z, Y will be adjusted based on mesh bounds
          skinnedMesh.position.set(
            relativeX,         // X: relative to center (keep relative positions)
            0,                 // Y: temporary, will be adjusted below
            -relativeZ        // Z: flip Z and use relative position
          )

          // Calculate mesh bounding box to find the lowest point (feet)
          // This is in local space (mesh origin is at neck)
          geometry.computeBoundingBox()
          const bbox = geometry.boundingBox
          if (bbox) {
            const minY = bbox.min.y  // This is negative (feet are below neck/origin)
            // Adjust Y position so that the lowest point (feet) is at ground level (Y=0)
            skinnedMesh.position.y = -minY
            console.log(`[Viewer] Person ${personIndex} positioned at:`, {
              original: rootTrans,
              center: [centerX, centerZ],
              relative: [relativeX, relativeZ],
              meshMinY: minY,
              finalPosition: skinnedMesh.position.toArray(),
              note: 'Centered and placed on ground, keeping relative positions'
            })
          } else {
            console.log(`[Viewer] Person ${personIndex} positioned at:`, {
              original: rootTrans,
              relative: [relativeX, relativeZ],
              note: 'Could not compute bounding box, using relative position'
            })
          }
        }

        scene.add(skinnedMesh)

        // Skeleton helpers
        const helpersGroup = new THREE.Group()

        // Joint spheres
        skel.joint_positions.forEach((pos) => {
          const sphere = new THREE.Mesh(
            new THREE.SphereGeometry(0.02, 12, 12),
            new THREE.MeshBasicMaterial({
              color: isSelected ? 0xff6688 : 0xff4466
            })
          )
          sphere.position.set(pos[0], pos[1], pos[2])
          helpersGroup.add(sphere)
        })

        // Bone lines
        const linePairs = []
        skel.parents.forEach((parentIdx, childIdx) => {
          if (parentIdx >= 0) {
            linePairs.push([parentIdx, childIdx])
          }
        })

        if (linePairs.length > 0) {
          const linePositions = new Float32Array(linePairs.length * 6)
          linePairs.forEach(([pIdx, cIdx], i) => {
            const pPos = skel.joint_positions[pIdx]
            const cPos = skel.joint_positions[cIdx]
            const offset = i * 6
            linePositions[offset + 0] = pPos[0]
            linePositions[offset + 1] = pPos[1]
            linePositions[offset + 2] = pPos[2]
            linePositions[offset + 3] = cPos[0]
            linePositions[offset + 4] = cPos[1]
            linePositions[offset + 5] = cPos[2]
          })

          const lineGeometry = new THREE.BufferGeometry()
          lineGeometry.setAttribute('position', new THREE.BufferAttribute(linePositions, 3))
          const lines = new THREE.LineSegments(
            lineGeometry,
            new THREE.LineBasicMaterial({
              color: isSelected ? 0x77ccff : 0x55aaff
            })
          )
          helpersGroup.add(lines)
        }

        // Apply same position offset to helpers
        if (metadata && metadata.root_translation) {
          const rootTrans = metadata.root_translation
          const relativeX = rootTrans[0] - centerX
          const relativeZ = rootTrans[2] - centerZ
          // Use same Y as mesh (after adjustment)
          helpersGroup.position.set(relativeX, skinnedMesh.position.y, -relativeZ)
        }

        scene.add(helpersGroup)

        // Ensure animation targets include head mapping if we have a resolved head bone
        const animationTargets = { ...rigData.animation_targets }
        if (headBoneIdx >= 0 && animationTargets.head === undefined) {
          animationTargets.head = headBoneIdx
          console.log(`[Viewer] Person ${displayPersonNumber} (index ${personIndex}) - Added fallback head animation target at bone ${headBoneIdx}`)
        }

        personsRef.current.push({
          mesh: skinnedMesh,
          bones,
          helpers: helpersGroup,
          animationTargets
        })
      })

      console.log('[Viewer] Loaded', personsRef.current.length, 'person(s)')

      // Focus camera on all meshes
      if (cameraRef.current && controlsRef.current && personsRef.current.length > 0) {
        const box = new THREE.Box3()
        personsRef.current.forEach(p => {
          if (p.mesh) box.expandByObject(p.mesh)
        })

        const center = box.getCenter(new THREE.Vector3())
        const size = box.getSize(new THREE.Vector3())

        controlsRef.current.target.copy(center)

        const maxDim = Math.max(size.x, size.y, size.z)
        const fov = cameraRef.current.fov * (Math.PI / 180)
        let cameraZ = Math.abs(maxDim / 2 / Math.tan(fov / 2)) * 2.5

        cameraRef.current.position.set(
          center.x,
          center.y + size.y * 0.3,
          center.z + cameraZ
        )

        cameraRef.current.lookAt(center)
        controlsRef.current.update()

        console.log('[Viewer] Camera positioned')
      }

      setIsLoading(false)
    } catch (err) {
      console.error('[Viewer] Load error:', err)
      setError(`Failed to load models: ${err.message}`)
      setIsLoading(false)
    }
  }, [allRigData])

  // Apply saved rotations to a specific person
  const applyPersonRotations = useCallback((personIndex, rotations) => {
    const personData = personsRef.current[personIndex]
    if (!personData || !personData.bones || !personData.animationTargets) {
      return
    }

    const { animationTargets } = personData

    // Reset to bind pose first
    if (personData.mesh && personData.mesh.skeleton) {
      personData.mesh.skeleton.pose()
    }

    // Apply saved rotations
    Object.entries(rotations || {}).forEach(([jointName, rotation]) => {
      const boneIdx = animationTargets[jointName]
      if (boneIdx !== undefined && personData.bones[boneIdx]) {
        const bone = personData.bones[boneIdx]
        bone.rotation.set(
          rotation.x || 0,
          rotation.y || 0,
          rotation.z || 0
        )
      }
    })

    // Update skeleton
    if (personData.mesh && personData.mesh.skeleton) {
      personData.bones.forEach(bone => {
        bone.updateMatrixWorld(false)
      })
      personData.mesh.skeleton.update()
    }
  }, [])

  // Update selection highlight - only when selectedPerson changes
  useEffect(() => {
    console.log('[Viewer] Selection highlight effect triggered, selectedPerson:', selectedPerson)
    console.log('[Viewer] Persons count:', personsRef.current.length)

    personsRef.current.forEach((person, idx) => {
      const isSelected = idx === selectedPerson
      console.log(`[Viewer] Person ${idx} - isSelected:`, isSelected)

      if (person.mesh && person.mesh.material) {
        console.log(`[Viewer] Person ${idx} - updating mesh material`)
        person.mesh.material.color.setHex(isSelected ? 0x4aefff : 0x4a9eff)
        person.mesh.material.emissive.setHex(isSelected ? 0x002244 : 0x000000)
        person.mesh.material.emissiveIntensity = isSelected ? 0.3 : 0
        person.mesh.material.needsUpdate = true
      } else {
        console.warn(`[Viewer] Person ${idx} - mesh or material missing`)
      }

      // Apply saved rotations to non-selected persons to maintain their poses
      // Don't apply to selected person here - it will be handled by the jointRotations effect
      if (!isSelected) {
        const savedRotations = jointRotationsByPerson?.[idx]
        if (savedRotations && Object.keys(savedRotations).length > 0) {
          applyPersonRotations(idx, savedRotations)
        }
      }

      // Update helper colors
      if (person.helpers) {
        person.helpers.children.forEach(child => {
          if (child.type === 'Mesh' && child.material) {
            child.material.color.setHex(isSelected ? 0xff6688 : 0xff4466)
            child.material.needsUpdate = true
          } else if (child.type === 'LineSegments' && child.material) {
            child.material.color.setHex(isSelected ? 0x77ccff : 0x55aaff)
            child.material.needsUpdate = true
          }
        })
      }
    })
  }, [selectedPerson, applyPersonRotations, jointRotationsByPerson])

  // Apply joint rotations to selected person only
  useEffect(() => {
    console.log('[Viewer] Apply rotations effect triggered')
    console.log('[Viewer] selectedPerson:', selectedPerson)
    console.log('[Viewer] personsRef.current.length:', personsRef.current.length)
    console.log('[Viewer] jointRotations:', jointRotations)

    if (selectedPerson < 0 || selectedPerson >= personsRef.current.length) {
      console.warn('[Viewer] Selected person out of range')
      return
    }

    const selectedPersonData = personsRef.current[selectedPerson]
    if (!selectedPersonData) {
      console.warn('[Viewer] Selected person data not found')
      return
    }

    if (!selectedPersonData.bones) {
      console.warn('[Viewer] Selected person has no bones')
      return
    }

    console.log('[Viewer] Selected person has', selectedPersonData.bones.length, 'bones')

    const { animationTargets } = selectedPersonData
    if (!animationTargets) {
      console.warn('[Viewer] Selected person has no animation targets')
      return
    }

    console.log('[Viewer] Animation targets:', animationTargets)

    // Reset all bones to bind pose first
    if (selectedPersonData.mesh && selectedPersonData.mesh.skeleton) {
      selectedPersonData.mesh.skeleton.pose() // Reset to bind pose
    }

    // Apply rotations to bones
    Object.entries(jointRotations).forEach(([jointName, rotation]) => {
      const boneIdx = animationTargets[jointName]

      if (boneIdx === undefined) {
        console.warn(`[Viewer] Joint "${jointName}" not in animation targets`)
        return
      }

      if (!selectedPersonData.bones[boneIdx]) {
        console.warn(`[Viewer] Bone ${boneIdx} not found for joint "${jointName}"`)
        return
      }

      const bone = selectedPersonData.bones[boneIdx]
      console.log(`[Viewer] Applying rotation to ${jointName} (bone ${boneIdx}):`, rotation)
      console.log(`[Viewer]   - Bone name: ${bone.name}, Parent: ${bone.parent?.name || 'none'}`)

      // Apply rotation in local space
      bone.rotation.set(
        rotation.x || 0,
        rotation.y || 0,
        rotation.z || 0
      )
    })

    // Update skeleton and mesh after all rotations are applied
    if (selectedPersonData.mesh && selectedPersonData.mesh.skeleton) {
      // Update bone matrices
      selectedPersonData.bones.forEach(bone => {
        bone.updateMatrixWorld(false) // Update from local to world
      })
      // Update skeleton
      selectedPersonData.mesh.skeleton.update()
    }
  }, [jointRotations, selectedPerson])

  // Control visibility
  useEffect(() => {
    personsRef.current.forEach(person => {
      if (!person.helpers) return

      person.helpers.visible = showJoints

      person.helpers.children.forEach(child => {
        // Show both joints (spheres) and bones (lines) based on showJoints
        child.visible = showJoints
      })
    })
  }, [showJoints])

  // ── Helper: build a girth ring tube from cross-section vertices at a given Y ──
  // Mirrors the backend's radial-binning + CatmullRomCurve3 approach.
  // When spineInfo is provided the ring lies in the plane perpendicular to the
  // spine axis (hip→shoulder) rather than the world-horizontal plane, so it
  // looks correct even on bent or leaning bodies.
  // Returns a THREE.Mesh or null on failure.
  const buildGirthRing = useCallback((meshData, targetY, color, xBounds = null, initialTolerance = 0.015, armExclusionCenters = [], spineInfo = null, armRadius = 0.12) => {
    try {
      // ── Determine ring plane ──
      // Default: world-horizontal (normal = [0,1,0])
      let nx = 0, ny = 1, nz = 0   // plane normal (unit vector)
      let cx = 0, cy = targetY, cz = 0  // ring centre point (on spine at targetY)

      if (spineInfo) {
        const { hipCenter3D, spineDir } = spineInfo
        const [snx, sny, snz] = spineDir
        // Only tilt when spine has meaningful Y component (avoid divide-by-zero)
        if (Math.abs(sny) > 0.2) {
          nx = snx; ny = sny; nz = snz
          // spineDir is normalized → spine at targetY: t = (targetY - hipY) / sny
          const [hx, hy, hz] = hipCenter3D
          const t = (targetY - hy) / sny
          cx = hx + t * snx
          cy = targetY
          cz = hz + t * snz
        }
      }

      let tolerance = initialTolerance
      let nearbyVerts = []
      for (let attempt = 0; attempt < 6 && nearbyVerts.length < 20; attempt++) {
        nearbyVerts = []
        for (let i = 0; i < meshData.vertices.length; i++) {
          const v = meshData.vertices[i]
          const inX = xBounds ? (v[0] >= xBounds[0] && v[0] <= xBounds[1]) : true
          // Signed distance from vertex to ring plane (perpendicular to spine)
          const planeDist = Math.abs(nx*(v[0]-cx) + ny*(v[1]-cy) + nz*(v[2]-cz))
          if (planeDist <= tolerance && inX) {
            nearbyVerts.push({ x: v[0], z: v[2] })
          }
        }
        tolerance *= 1.5
      }

      if (nearbyVerts.length < 12) return null

      // ── Per-arm exclusion (mirrors backend _torso_girth arm_exclusion_centers) ──
      // Removes vertices within 0.12 m of each interpolated arm-bone center in XZ.
      if (armExclusionCenters.length > 0) {
        const ARM_RADIUS_SQ = armRadius * armRadius
        nearbyVerts = nearbyVerts.filter(p => {
          for (const center of armExclusionCenters) {
            const dx = p.x - center[0], dz = p.z - center[2]
            if (dx * dx + dz * dz <= ARM_RADIUS_SQ) return false
          }
          return true
        })
        if (nearbyVerts.length < 8) return null
      }

      // Centroid of the XZ cross-section (for radial binning origin)
      let centX = 0, centZ = 0
      nearbyVerts.forEach(p => { centX += p.x; centZ += p.z })
      centX /= nearbyVerts.length
      centZ /= nearbyVerts.length

      // Radial binning – mirrors backend convex-hull approach (keeps outermost per angular bin)
      const numBins = 72
      const binSize = (2 * Math.PI) / numBins
      const bins = new Array(numBins).fill(null)

      nearbyVerts.forEach(p => {
        const dx = p.x - centX
        const dz = p.z - centZ
        const angle = Math.atan2(dz, dx) + Math.PI // [0, 2π]
        const binIdx = Math.min(Math.floor(angle / binSize), numBins - 1)
        const dist = Math.sqrt(dx * dx + dz * dz)
        if (bins[binIdx] === null || dist > bins[binIdx].dist) {
          bins[binIdx] = { x: p.x, z: p.z, dist }
        }
      })

      // ── Outlier rejection: remove arm/hand spikes ──
      // The body trunk has a consistent radial profile; arms/hands are thin
      // appendages that appear as angular bins with anomalously large distances.
      // Filter any bin whose max-distance is more than 2σ above the mean.
      const filledBins = bins.filter(b => b !== null)
      if (filledBins.length >= 6) {
        const meanDist = filledBins.reduce((s, b) => s + b.dist, 0) / filledBins.length
        const variance  = filledBins.reduce((s, b) => s + (b.dist - meanDist) ** 2, 0) / filledBins.length
        const stdDist   = Math.sqrt(variance)
        const maxAllowed = meanDist + 2.0 * stdDist
        for (let i = 0; i < numBins; i++) {
          if (bins[i] && bins[i].dist > maxAllowed) bins[i] = null
        }
      }

      const ringPoints = []
      for (let i = 0; i < numBins; i++) {
        if (bins[i] !== null) {
          const rx = bins[i].x
          const rz = bins[i].z
          // For a tilted ring plane (normal = [nx,ny,nz], centre = [cx,cy,cz]):
          //   nx*(rx-cx) + ny*(ry-cy) + nz*(rz-cz) = 0
          //   → ry = cy - (nx*(rx-cx) + nz*(rz-cz)) / ny
          // When ny≈1 (no tilt) this reduces to ry = cy = targetY.
          const ry = Math.abs(ny) > 1e-6
            ? cy - (nx * (rx - cx) + nz * (rz - cz)) / ny
            : targetY
          ringPoints.push(new THREE.Vector3(rx, ry, rz))
        }
      }

      if (ringPoints.length < 8) return null

      const ringCurve = new THREE.CatmullRomCurve3(ringPoints, true, 'centripetal', 0.5)
      const ringTubeGeo = new THREE.TubeGeometry(ringCurve, 96, 0.005, 8, true)
      const ringTubeMat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.92 })
      return new THREE.Mesh(ringTubeGeo, ringTubeMat)
    } catch (err) {
      console.warn('[Viewer] buildGirthRing failed at Y=', targetY, err)
      return null
    }
  }, [])

  // ── Helper: estimate waist Y from vertices (mirrors backend absolute-height anchor) ──
  // Uses absolute stature proportion, not hip-relative, to match backend exactly.
  const estimateWaistLevelY = useCallback((meshData, hipY, shoulderY, xLo, xHi) => {
    try {
      // Derive actual mesh height (ground → crown) from all vertices.
      let groundY = Infinity, topY = -Infinity
      for (let i = 0; i < meshData.vertices.length; i++) {
        const y = meshData.vertices[i][1]
        if (y < groundY) groundY = y
        if (y > topY)    topY    = y
      }
      const actualHeight = topY - groundY
      // "Just above the navel" zone — mirrors updated backend:
      //   60 % ≈ navel level  (floor; below this is the lower belly)
      //   68 % ≈ lower rib    (ceiling; well below underbust at ~73–74 %)
      const scanStart = groundY + 0.60 * actualHeight
      const scanEnd   = groundY + 0.68 * actualHeight
      const numSteps = 20
      let minApproxCirc = Infinity
      let minY = null

      for (let step = 0; step < numSteps; step++) {
        const scanY = scanStart + step * (scanEnd - scanStart) / (numSteps - 1)
        const sliceVerts = []
        for (let i = 0; i < meshData.vertices.length; i++) {
          const v = meshData.vertices[i]
          if (Math.abs(v[1] - scanY) <= 0.02 && v[0] >= xLo && v[0] <= xHi) {
            sliceVerts.push(v)
          }
        }
        if (sliceVerts.length < 8) continue

        const xVals = sliceVerts.map(v => v[0])
        const zVals = sliceVerts.map(v => v[2])
        const xRange = Math.max(...xVals) - Math.min(...xVals)
        const zRange = Math.max(...zVals) - Math.min(...zVals)
        // Ramanujan ellipse circumference approximation
        const a = Math.max(xRange, zRange) / 2
        const b = Math.min(xRange, zRange) / 2
        const approxCirc = Math.PI * (3 * (a + b) - Math.sqrt((3 * a + b) * (a + 3 * b)))

        if (approxCirc < minApproxCirc) {
          minApproxCirc = approxCirc
          minY = scanY
        }
      }
      return minY
    } catch {
      return null
    }
  }, [])

  // Measurement visualization lines (shoulder arc + girth rings)
  useEffect(() => {
    const scene = sceneRef.current
    if (!scene) return

    // Clean up previous measurement visualization
    if (measurementGroupRef.current) {
      scene.remove(measurementGroupRef.current)
      measurementGroupRef.current.traverse(child => {
        if (child.geometry) child.geometry.dispose()
        if (child.material) {
          if (Array.isArray(child.material)) {
            child.material.forEach(m => m.dispose())
          } else {
            child.material.dispose()
          }
        }
      })
      measurementGroupRef.current = null
    }

    if (!showMeasurementLines || !allRigData || selectedPerson < 0) return
    if (selectedPerson >= allRigData.length) return

    const rigData = allRigData[selectedPerson]
    if (!rigData) return

    const { mesh: meshData, skeleton: skel } = rigData
    const measurementGroup = new THREE.Group()

    // ── Find landmark joint indices ──
    const findJoint = (name) => skel.joint_names.indexOf(name)

    let leftAcromionIdx = findJoint('left_acromion')
    let rightAcromionIdx = findJoint('right_acromion')

    // Fallback to left_shoulder / right_shoulder if acromion not found
    if (leftAcromionIdx < 0) leftAcromionIdx = findJoint('left_shoulder')
    if (rightAcromionIdx < 0) rightAcromionIdx = findJoint('right_shoulder')

    const leftShoulderIdx = leftAcromionIdx >= 0 ? leftAcromionIdx : findJoint('left_shoulder')
    const rightShoulderIdx = rightAcromionIdx >= 0 ? rightAcromionIdx : findJoint('right_shoulder')
    const leftHipIdx = findJoint('left_hip')
    const rightHipIdx = findJoint('right_hip')

    // Torso geometry references
    let shoulderCenterY = null, hipCenterY = null, torsoSpan = null
    let torsoXLo = null, torsoXHi = null

    let spineInfo = null   // { hipCenter3D, spineDir } for spine-aligned rings

    if (leftShoulderIdx >= 0 && rightShoulderIdx >= 0 && leftHipIdx >= 0 && rightHipIdx >= 0) {
      const ls = skel.joint_positions[leftShoulderIdx]
      const rs = skel.joint_positions[rightShoulderIdx]
      const lh = skel.joint_positions[leftHipIdx]
      const rh = skel.joint_positions[rightHipIdx]
      shoulderCenterY = (ls[1] + rs[1]) / 2
      hipCenterY = (lh[1] + rh[1]) / 2
      torsoSpan = shoulderCenterY - hipCenterY

      // Torso X-bounds to exclude arm vertices (same as backend: acromions ± 5%)
      const torsoXMin = Math.min(ls[0], rs[0])
      const torsoXMax = Math.max(ls[0], rs[0])
      const torsoXPad = (torsoXMax - torsoXMin) * 0.05
      torsoXLo = torsoXMin - torsoXPad
      torsoXHi = torsoXMax + torsoXPad

      // ── Spine direction (hip centre → shoulder centre, normalized) ──
      // Used by buildGirthRing to orient all rings perpendicular to the spine
      // so they look correct even when the person is bent or leaning.
      const hipCenter3D    = [(lh[0]+rh[0])/2, hipCenterY,    (lh[2]+rh[2])/2]
      const shoulderCenter = [(ls[0]+rs[0])/2, shoulderCenterY, (ls[2]+rs[2])/2]
      const sdx = shoulderCenter[0] - hipCenter3D[0]
      const sdy = shoulderCenter[1] - hipCenter3D[1]
      const sdz = shoulderCenter[2] - hipCenter3D[2]
      const sdLen = Math.sqrt(sdx*sdx + sdy*sdy + sdz*sdz)
      if (sdLen > 1e-6) {
        spineInfo = {
          hipCenter3D,
          spineDir: [sdx/sdLen, sdy/sdLen, sdz/sdLen]
        }
      }
    }

    // ── 1) Shoulder Width (Surface Distance) ──
    // Red/orange curve across the back surface from left acromion → right acromion
    try {
      if (leftAcromionIdx >= 0 && rightAcromionIdx >= 0) {
        const lp = skel.joint_positions[leftAcromionIdx]
        const rp = skel.joint_positions[rightAcromionIdx]

        const leftVec = new THREE.Vector3(lp[0], lp[1], lp[2])
        const rightVec = new THREE.Vector3(rp[0], rp[1], rp[2])
        const shoulderLevelY = (lp[1] + rp[1]) / 2

        let tolerance = 0.02
        let sliceVerts = []
        for (let attempt = 0; attempt < 4 && sliceVerts.length < 10; attempt++) {
          sliceVerts = []
          for (let i = 0; i < meshData.vertices.length; i++) {
            const v = meshData.vertices[i]
            if (Math.abs(v[1] - shoulderLevelY) <= tolerance) sliceVerts.push(v)
          }
          tolerance *= 1.5
        }

        let centroidZ = 0
        sliceVerts.forEach(v => { centroidZ += v[2] })
        centroidZ /= Math.max(1, sliceVerts.length)

        let nearbyVerts = sliceVerts
          .filter(v => v[2] < centroidZ)
          .map(v => ({ x: v[0], z: v[2] }))

        if (nearbyVerts.length < 5) {
          nearbyVerts = sliceVerts
            .filter(v => v[2] < centroidZ + 0.01)
            .map(v => ({ x: v[0], z: v[2] }))
        }

        if (nearbyVerts.length > 5) {
          let zSum = 0
          nearbyVerts.forEach(v => { zSum += v.z })
          const zMean = zSum / nearbyVerts.length
          let zSqSum = 0
          nearbyVerts.forEach(v => { zSqSum += (v.z - zMean) ** 2 })
          const zStd = Math.sqrt(zSqSum / nearbyVerts.length) + 1e-6
          const zClip = zMean - 2.5 * zStd
          nearbyVerts = nearbyVerts.filter(v => v.z >= zClip)

          const minX = Math.min(lp[0], rp[0])
          const maxX = Math.max(lp[0], rp[0])
          const numBins = 15
          const binSize = (maxX - minX) / numBins
          const bins = new Array(numBins).fill(null).map(() => [])
          for (const v of nearbyVerts) {
            if (v.x >= minX && v.x <= maxX) {
              let binIdx = Math.floor((v.x - minX) / binSize)
              if (binIdx >= numBins) binIdx = numBins - 1
              bins[binIdx].push(v)
            }
          }

          const curvePts = [leftVec]
          for (let i = 0; i < numBins; i++) {
            if (bins[i].length > 0) {
              bins[i].sort((a, b) => a.z - b.z)
              const nPosterior = Math.max(1, Math.floor(bins[i].length * 0.30))
              const cluster = bins[i].slice(0, nPosterior)
              const midIdx = Math.floor(cluster.length / 2)
              const medianVert = cluster[midIdx]
              curvePts.push(new THREE.Vector3(medianVert.x, shoulderLevelY, medianVert.z))
            }
          }
          curvePts.push(rightVec)
          curvePts.sort((a, b) => a.x - b.x)

          if (curvePts.length >= 3) {
            const backCurve = new THREE.CatmullRomCurve3(curvePts, false, 'centripetal', 0.5)
            const tubeGeo = new THREE.TubeGeometry(backCurve, 48, 0.005, 8, false)
            measurementGroup.add(new THREE.Mesh(tubeGeo, new THREE.MeshBasicMaterial({ color: 0xff0000 })))
          } else {
            measurementGroup.add(new THREE.Mesh(
              new THREE.TubeGeometry(new THREE.LineCurve3(leftVec, rightVec), 8, 0.005, 8, false),
              new THREE.MeshBasicMaterial({ color: 0xff0000 })
            ))
          }
        } else {
          measurementGroup.add(new THREE.Mesh(
            new THREE.TubeGeometry(new THREE.LineCurve3(leftVec, rightVec), 8, 0.005, 8, false),
            new THREE.MeshBasicMaterial({ color: 0xff0000 })
          ))
        }

        // Landmark spheres at acromion points
        ;[leftVec, rightVec].forEach(pos => {
          const sphere = new THREE.Mesh(
            new THREE.SphereGeometry(0.012, 12, 12),
            new THREE.MeshBasicMaterial({ color: 0xffcc00 })
          )
          sphere.position.copy(pos)
          measurementGroup.add(sphere)
        })
      }
    } catch (err) {
      console.warn('[Viewer] Section 1 (shoulder arc) failed:', err)
    }

    // ── 2) Chest / Bust Circumference Ring ──
    // Green ring at bust/nipple line – matches backend chest_girth_level_y = hip + 0.74 * torsoSpan
    try {
      if (shoulderCenterY !== null) {
        const bustLevelY = hipCenterY + 0.74 * torsoSpan
        const ring = buildGirthRing(meshData, bustLevelY, 0x00ff88, [torsoXLo, torsoXHi], 0.015, [], spineInfo)
        if (ring) measurementGroup.add(ring)
      }
    } catch (err) {
      console.warn('[Viewer] Section 2 (chest ring) failed:', err)
    }

    // ── 3) Waist Girth Ring ──
    // Cyan ring at narrowest torso level – mirrors backend _scan_min_circumference
    try {
      if (shoulderCenterY !== null) {
        const mData = measurementsByPerson?.[selectedPerson]
        // Prefer exact waist_level_y from measurements (same value backend used)
        let waistLevelY = mData?.metadata?.waist_level_y ?? mData?.landmarks?.waist_level ?? null

        // Safety check: waist must be below the shoulder level.  If the backend
        // returned a value in the armpit/underbust region (above shoulder), discard
        // it and fall back to the frontend estimate.
        if (waistLevelY !== null && shoulderCenterY !== null && waistLevelY >= shoulderCenterY) {
          console.warn('[Viewer] Discarding backend waist_level_y', waistLevelY, '≥ shoulderCenterY', shoulderCenterY)
          waistLevelY = null
        }

        // If not available yet, estimate from vertex scan (mirrors backend logic)
        if (waistLevelY == null) {
          waistLevelY = estimateWaistLevelY(meshData, hipCenterY, shoulderCenterY, torsoXLo, torsoXHi)
        }

        if (waistLevelY != null) {
          // ── Compute per-arm exclusion centers at waistLevelY ──
          // Uses full arm chain (shoulder→elbow→wrist + extrapolation) so that
          // arm exclusion works at all waist scan levels, including those below
          // the elbow where shoulder→elbow interpolation alone returns null.
          const _waistSegCenter = (a, b, y) => {
            if (!a || !b) return null
            const dy = b[1] - a[1]
            if (Math.abs(dy) < 1e-6) return null
            const t = (y - a[1]) / dy
            if (t < 0.0 || t > 1.0) return null
            return [a[0] + t * (b[0] - a[0]), y, a[2] + t * (b[2] - a[2])]
          }
          const _waistArmCenterAtY = (shoulder, elbow, wrist, y) => {
            // 1. shoulder→elbow
            let c = _waistSegCenter(shoulder, elbow, y)
            if (c) return c
            // 2. elbow→wrist
            c = _waistSegCenter(elbow, wrist, y)
            if (c) return c
            // 3. wrist positional fallback
            if (wrist && Math.abs(wrist[1] - y) < 0.15) return [wrist[0], y, wrist[2]]
            // 4. Extrapolate shoulder→elbow beyond elbow (t up to 2.0)
            if (shoulder && elbow) {
              const dy = elbow[1] - shoulder[1]
              if (Math.abs(dy) > 1e-6) {
                const t = (y - shoulder[1]) / dy
                if (t > 1.0 && t <= 2.0)
                  return [shoulder[0] + t * (elbow[0] - shoulder[0]), y, shoulder[2] + t * (elbow[2] - shoulder[2])]
              }
            }
            return null
          }

          const leftElbowIdx  = findJoint('left_elbow')
          const rightElbowIdx = findJoint('right_elbow')
          const leftWristIdx3  = findJoint('left_wrist')
          const rightWristIdx3 = findJoint('right_wrist')
          const lsPos = leftShoulderIdx  >= 0 ? skel.joint_positions[leftShoulderIdx]  : null
          const rsPos = rightShoulderIdx >= 0 ? skel.joint_positions[rightShoulderIdx] : null
          const lePos = leftElbowIdx  >= 0 ? skel.joint_positions[leftElbowIdx]  : null
          const rePos = rightElbowIdx >= 0 ? skel.joint_positions[rightElbowIdx] : null
          const lwPos = leftWristIdx3  >= 0 ? skel.joint_positions[leftWristIdx3]  : null
          const rwPos = rightWristIdx3 >= 0 ? skel.joint_positions[rightWristIdx3] : null

          const waistArmCenters = []
          const lc = _waistArmCenterAtY(lsPos, lePos, lwPos, waistLevelY)
          const rc = _waistArmCenterAtY(rsPos, rePos, rwPos, waistLevelY)
          if (lc) waistArmCenters.push(lc)
          if (rc) waistArmCenters.push(rc)

          const ring = buildGirthRing(meshData, waistLevelY, 0x00ccff, [torsoXLo, torsoXHi], 0.015, waistArmCenters, spineInfo)
          if (ring) measurementGroup.add(ring)
        }
      }
    } catch (err) {
      console.warn('[Viewer] Section 3 (waist ring) failed:', err)
    }

    // ── 4) Hip Girth Ring ──
    // Orange ring at the greater-trochanter level (ISO 7250-1 maximum girth).
    // Backend scans [50 %, 57 %] of stature for the maximum girth and returns
    // the exact Y in metadata.hip_girth_level_y.  Fallback: 53 % of stature
    // (centre of the greater-trochanter zone for an average adult).
    try {
      if (leftHipIdx >= 0 && rightHipIdx >= 0) {
        // Prefer the exact Y found by the backend maximum-girth scan.
        // Derive mesh height for proportional fallback.
        let hGroundY = Infinity, hTopY = -Infinity
        for (let i = 0; i < meshData.vertices.length; i++) {
          const vy = meshData.vertices[i][1]
          if (vy < hGroundY) hGroundY = vy
          if (vy > hTopY)   hTopY   = vy
        }
        const hMeshH = hTopY - hGroundY

        const mDataH = measurementsByPerson?.[selectedPerson]
        const hipGirthLevelY = mDataH?.metadata?.hip_girth_level_y
          ?? mDataH?.landmarks?.hip_girth_level
          ?? (hGroundY + 0.53 * hMeshH)

        // Interpolate arm centre along a single bone segment a→b at height y
        const _segCenter = (a, b, y) => {
          if (!a || !b) return null
          const dy = b[1] - a[1]
          if (Math.abs(dy) < 1e-6) return null
          const t = (y - a[1]) / dy
          if (t < 0.0 || t > 1.0) return null
          return [a[0] + t * (b[0] - a[0]), y, a[2] + t * (b[2] - a[2])]
        }

        // Walk full arm chain: shoulder→elbow→wrist, then wrist-position fallback.
        // Also extrapolates shoulder→elbow direction beyond the elbow (up to 2× segment
        // length) so that hip-level arm centers are found even when the wrist joint
        // doesn't exist in the MHR70 skeleton and the hip is below the elbow.
        const _fullArmCenterAtY = (shoulder, elbow, wrist, y) => {
          let c = _segCenter(shoulder, elbow, y)
          if (c) return c
          c = _segCenter(elbow, wrist, y)
          if (c) return c
          if (wrist && Math.abs(wrist[1] - y) < 0.15) return [wrist[0], y, wrist[2]]
          // Extrapolate shoulder→elbow direction beyond elbow (t up to 2.0)
          if (shoulder && elbow) {
            const dy = elbow[1] - shoulder[1]
            if (Math.abs(dy) > 1e-6) {
              const t = (y - shoulder[1]) / dy
              if (t > 1.0 && t <= 2.0) {
                return [shoulder[0] + t * (elbow[0] - shoulder[0]), y, shoulder[2] + t * (elbow[2] - shoulder[2])]
              }
            }
          }
          return null
        }

        const leftElbowIdx2  = findJoint('left_elbow')
        const rightElbowIdx2 = findJoint('right_elbow')
        const leftWristIdx   = findJoint('left_wrist')
        const rightWristIdx  = findJoint('right_wrist')
        const lsH = leftShoulderIdx  >= 0 ? skel.joint_positions[leftShoulderIdx]  : null
        const rsH = rightShoulderIdx >= 0 ? skel.joint_positions[rightShoulderIdx] : null
        const leH = leftElbowIdx2  >= 0 ? skel.joint_positions[leftElbowIdx2]  : null
        const reH = rightElbowIdx2 >= 0 ? skel.joint_positions[rightElbowIdx2] : null
        const lwH = leftWristIdx   >= 0 ? skel.joint_positions[leftWristIdx]   : null
        const rwH = rightWristIdx  >= 0 ? skel.joint_positions[rightWristIdx]  : null

        const hipArmCenters = []
        const lhc = _fullArmCenterAtY(lsH, leH, lwH, hipGirthLevelY)
        const rhc = _fullArmCenterAtY(rsH, reH, rwH, hipGirthLevelY)
        if (lhc) hipArmCenters.push(lhc)
        if (rhc) hipArmCenters.push(rhc)

        // No X-bounds: hips can be wider than shoulder breadth.
        // Arm exclusion (radius 0.15 m) handles the arm vertices.
        const ring = buildGirthRing(meshData, hipGirthLevelY, 0xff8800, null, 0.020, hipArmCenters, spineInfo, 0.15)
        if (ring) measurementGroup.add(ring)
      }
    } catch (err) {
      console.warn('[Viewer] Section 4 (hip ring) failed:', err)
    }

    // ── 5) Trouser Waist Girth Ring ──
    // Gold ring.  Backend scans [60 %, 63 %] of stature for minimum girth
    // (same algorithm as waist_girth) and returns the exact Y in metadata.
    // Front-end fallback: midpoint of the same scan range (61.5 % of stature).
    try {
      if (leftHipIdx >= 0 && rightHipIdx >= 0) {
        // Mesh height for proportional fallback
        let twGroundY = Infinity, twTopY = -Infinity
        for (let i = 0; i < meshData.vertices.length; i++) {
          const vy = meshData.vertices[i][1]
          if (vy < twGroundY) twGroundY = vy
          if (vy > twTopY)    twTopY    = vy
        }
        const twMeshH = twTopY - twGroundY

        // Prefer exact Y from backend (result of the 60–63 % minimum scan).
        // Fallback to scan-range midpoint (61.5 %) before measurements are fetched.
        const mDataTW = measurementsByPerson?.[selectedPerson]
        const trouserWaistY = mDataTW?.metadata?.trouser_waist_level_y
          ?? (twGroundY + 0.615 * twMeshH)

        // Full arm-chain exclusion (mirrors backend _full_arm_center_at_y).
        const leIdxTW = findJoint('left_elbow'),  reIdxTW = findJoint('right_elbow')
        const lwIdxTW = findJoint('left_wrist'),  rwIdxTW = findJoint('right_wrist')
        const _segTW = (a, b, y) => {
          if (!a || !b) return null
          const dy = b[1] - a[1]; if (Math.abs(dy) < 1e-6) return null
          const t = (y - a[1]) / dy; if (t < 0 || t > 1) return null
          return [a[0]+t*(b[0]-a[0]), y, a[2]+t*(b[2]-a[2])]
        }
        const _armTW = (sh, el, wr, y) => {
          let c = _segTW(sh, el, y); if (c) return c
          c = _segTW(el, wr, y);     if (c) return c
          if (wr && Math.abs(wr[1]-y) < 0.15) return [wr[0], y, wr[2]]
          if (sh && el) {
            const dy = el[1]-sh[1]; if (Math.abs(dy) > 1e-6) {
              const t = (y-sh[1])/dy
              if (t > 1 && t <= 2) return [sh[0]+t*(el[0]-sh[0]), y, sh[2]+t*(el[2]-sh[2])]
            }
          }
          return null
        }
        const lshTW = leftShoulderIdx  >= 0 ? skel.joint_positions[leftShoulderIdx]  : null
        const rshTW = rightShoulderIdx >= 0 ? skel.joint_positions[rightShoulderIdx] : null
        const leTW  = leIdxTW >= 0 ? skel.joint_positions[leIdxTW] : null
        const reTW  = reIdxTW >= 0 ? skel.joint_positions[reIdxTW] : null
        const lwTW  = lwIdxTW >= 0 ? skel.joint_positions[lwIdxTW] : null
        const rwTW  = rwIdxTW >= 0 ? skel.joint_positions[rwIdxTW] : null

        const twArms = []
        const lcTW = _armTW(lshTW, leTW, lwTW, trouserWaistY)
        const rcTW = _armTW(rshTW, reTW, rwTW, trouserWaistY)
        if (lcTW) twArms.push(lcTW)
        if (rcTW) twArms.push(rcTW)

        // X-bounds from hip joints + 0.30 m margin (pelvis can exceed shoulder breadth).
        const lh5 = skel.joint_positions[leftHipIdx]
        const rh5 = skel.joint_positions[rightHipIdx]
        const twXBounds = [Math.min(lh5[0],rh5[0])-0.30, Math.max(lh5[0],rh5[0])+0.30]
        const ring = buildGirthRing(meshData, trouserWaistY, 0xffcc00, twXBounds, 0.015, twArms, spineInfo, 0.15)
        if (ring) measurementGroup.add(ring)
      }
    } catch (err) {
      console.warn('[Viewer] Section 5 (trouser waist ring) failed:', err)
    }

    // ── 6) Seat Girth Ring ──
    // Magenta ring.  Backend scans [55 %, 57 %] of stature for minimum girth
    // (same algorithm as waist_girth) and returns the exact Y in metadata.
    // Front-end fallback: midpoint of the same scan range (56 % of stature).
    try {
      if (leftHipIdx >= 0 && rightHipIdx >= 0) {
        let sGroundY = Infinity, sTopY = -Infinity
        for (let i = 0; i < meshData.vertices.length; i++) {
          const vy = meshData.vertices[i][1]
          if (vy < sGroundY) sGroundY = vy
          if (vy > sTopY)    sTopY    = vy
        }
        const sMeshH = sTopY - sGroundY

        const mDataS = measurementsByPerson?.[selectedPerson]
        const seatY = mDataS?.metadata?.seat_level_y
          ?? (sGroundY + 0.56 * sMeshH)

        const leIdxS = findJoint('left_elbow'),  reIdxS = findJoint('right_elbow')
        const lwIdxS = findJoint('left_wrist'),  rwIdxS = findJoint('right_wrist')
        const _segS = (a, b, y) => {
          if (!a || !b) return null
          const dy = b[1]-a[1]; if (Math.abs(dy) < 1e-6) return null
          const t = (y-a[1])/dy; if (t < 0 || t > 1) return null
          return [a[0]+t*(b[0]-a[0]), y, a[2]+t*(b[2]-a[2])]
        }
        const _armS = (sh, el, wr, y) => {
          let c = _segS(sh, el, y); if (c) return c
          c = _segS(el, wr, y);     if (c) return c
          if (wr && Math.abs(wr[1]-y) < 0.15) return [wr[0], y, wr[2]]
          if (sh && el) {
            const dy = el[1]-sh[1]; if (Math.abs(dy) > 1e-6) {
              const t = (y-sh[1])/dy
              if (t > 1 && t <= 2) return [sh[0]+t*(el[0]-sh[0]), y, sh[2]+t*(el[2]-sh[2])]
            }
          }
          return null
        }
        const lshS = leftShoulderIdx  >= 0 ? skel.joint_positions[leftShoulderIdx]  : null
        const rshS = rightShoulderIdx >= 0 ? skel.joint_positions[rightShoulderIdx] : null
        const leS  = leIdxS >= 0 ? skel.joint_positions[leIdxS] : null
        const reS  = reIdxS >= 0 ? skel.joint_positions[reIdxS] : null
        const lwS  = lwIdxS >= 0 ? skel.joint_positions[lwIdxS] : null
        const rwS  = rwIdxS >= 0 ? skel.joint_positions[rwIdxS] : null

        const seatArms = []
        const lcS = _armS(lshS, leS, lwS, seatY)
        const rcS = _armS(rshS, reS, rwS, seatY)
        if (lcS) seatArms.push(lcS)
        if (rcS) seatArms.push(rcS)

        const lh6 = skel.joint_positions[leftHipIdx]
        const rh6 = skel.joint_positions[rightHipIdx]
        const seatXBounds = [Math.min(lh6[0],rh6[0])-0.30, Math.max(lh6[0],rh6[0])+0.30]
        const ring = buildGirthRing(meshData, seatY, 0xff44bb, seatXBounds, 0.020, seatArms, spineInfo, 0.15)
        if (ring) measurementGroup.add(ring)
      }
    } catch (err) {
      console.warn('[Viewer] Section 6 (seat ring) failed:', err)
    }

    // ── 7) Shoulder Girth Horizontal Ring ──
    // Purple ring at shoulder / acromion level
    try {
      if (shoulderCenterY !== null) {
        const ring = buildGirthRing(meshData, shoulderCenterY, 0xaa22ff, [torsoXLo, torsoXHi], 0.015, [], spineInfo)
        if (ring) measurementGroup.add(ring)
      }
    } catch (err) {
      console.warn('[Viewer] Section 7 (shoulder ring) failed:', err)
    }

    // ── Position the measurement group to match the person's mesh ──
    const personData = personsRef.current[selectedPerson]
    if (personData && personData.mesh) {
      measurementGroup.position.copy(personData.mesh.position)
    }

    scene.add(measurementGroup)
    measurementGroupRef.current = measurementGroup
  }, [showMeasurementLines, allRigData, selectedPerson, measurementsByPerson, buildGirthRing, estimateWaistLevelY])

  return (
    <div className="viewer-container">
      <div ref={mountRef} style={{ width: '100%', height: '100%' }} />

      {!allRigData && !error && (
        <div className="viewer-placeholder">
          <div className="placeholder-content">
            <div className="placeholder-icon">🎭</div>
            <h2>{t.uploadToStart}</h2>
            <p>{t.dragAndDrop}</p>
          </div>
        </div>
      )}

      {isLoading && (
        <div className="viewer-loading">
          <Text size="3" weight="bold">{t.loadingModel}</Text>
        </div>
      )}

      {error && (
        <div className="viewer-error">
          <Box p="4" style={{ background: 'var(--red-3)', borderRadius: '8px', border: '1px solid var(--red-6)' }}>
            <Text size="2" color="red" weight="bold" mb="2" style={{ display: 'block' }}>
              {t.errorLoading}
            </Text>
            <Text size="2" color="red">
              {error}
            </Text>
          </Box>
        </div>
      )}

      {allRigData && allRigData.length > 1 && (
        <div className="viewer-hint">
          <Text size="1" color="gray">
            {language === 'zh' ? '点击模型以选择人物' : 'Click on a model to select person'}
          </Text>
        </div>
      )}
    </div>
  )
}
