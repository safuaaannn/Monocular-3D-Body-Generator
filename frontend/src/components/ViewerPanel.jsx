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
  language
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

  // Measurement visualization lines (shoulder arc + chest circumference)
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
    const neckIdx = findJoint('neck')

    // Fallback to left_shoulder / right_shoulder if acromion not found
    if (leftAcromionIdx < 0) leftAcromionIdx = findJoint('left_shoulder')
    if (rightAcromionIdx < 0) rightAcromionIdx = findJoint('right_shoulder')

    // ── 1) Shoulder Width (Surface Distance) ──
    // Orange curve across the back surface from left acromion → right acromion
    if (leftAcromionIdx >= 0 && rightAcromionIdx >= 0) {
      const lp = skel.joint_positions[leftAcromionIdx]
      const rp = skel.joint_positions[rightAcromionIdx]

      const leftVec = new THREE.Vector3(lp[0], lp[1], lp[2])
      const rightVec = new THREE.Vector3(rp[0], rp[1], rp[2])

      const shoulderLevelY = (lp[1] + rp[1]) / 2

      // First pass: collect the shoulder-level slice to compute its own centroid Z.
      // Using the whole-mesh centroid (old approach) drifts the threshold toward the
      // front of the body and lets front-torso vertices leak into the "back" filter.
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

      // Centroid Z of the shoulder slice (front+back average = body center at this height)
      let centroidZ = 0
      sliceVerts.forEach(v => { centroidZ += v[2] })
      centroidZ /= Math.max(1, sliceVerts.length)

      // Second pass: strictly posterior half — Z < centroidZ, no +0.05 offset.
      // The +0.05 offset was the main cause of the path cutting through the interior.
      let nearbyVerts = sliceVerts
        .filter(v => v[2] < centroidZ)
        .map(v => ({ x: v[0], z: v[2] }))

      if (nearbyVerts.length < 5) {
        // Minimal fallback tolerance, still on the back side
        nearbyVerts = sliceVerts
          .filter(v => v[2] < centroidZ + 0.01)
          .map(v => ({ x: v[0], z: v[2] }))
      }

      if (nearbyVerts.length > 5) {
        // Z outlier rejection: remove vertices beyond 2.5σ behind the mean.
        // Absolute min-Z per bin would pick any mesh artifact sitting far behind
        // the body, creating a Z spike that inflates the visual arc by 20-50 cm.
        let zSum = 0
        nearbyVerts.forEach(v => { zSum += v.z })
        const zMean = zSum / nearbyVerts.length
        let zSqSum = 0
        nearbyVerts.forEach(v => { zSqSum += (v.z - zMean) ** 2 })
        const zStd = Math.sqrt(zSqSum / nearbyVerts.length) + 1e-6
        const zClip = zMean - 2.5 * zStd
        nearbyVerts = nearbyVerts.filter(v => v.z >= zClip)

        // X-bin the back-half vertices; use robust median-of-bottom-30% per bin.
        const minX = Math.min(lp[0], rp[0])
        const maxX = Math.max(lp[0], rp[0])
        const numBins = 15;
        const binSize = (maxX - minX) / numBins;

        // Group vertices into X-axis bins
        const bins = new Array(numBins).fill(null).map(() => []);
        for (const v of nearbyVerts) {
          if (v.x >= minX && v.x <= maxX) {
            let binIdx = Math.floor((v.x - minX) / binSize);
            if (binIdx >= numBins) binIdx = numBins - 1;
            bins[binIdx].push(v);
          }
        }

        const curvePts = [leftVec];

        // For each bin: sort by Z ascending, take bottom 30% (most posterior),
        // then use the median of that cluster — robust against local outliers.
        for (let i = 0; i < numBins; i++) {
          if (bins[i].length > 0) {
            bins[i].sort((a, b) => a.z - b.z)  // ascending: most posterior first
            const nPosterior = Math.max(1, Math.floor(bins[i].length * 0.30))
            const cluster = bins[i].slice(0, nPosterior)
            // Median Z of the cluster
            const midIdx = Math.floor(cluster.length / 2)
            const medianVert = cluster[midIdx]
            curvePts.push(new THREE.Vector3(medianVert.x, shoulderLevelY, medianVert.z));
          }
        }

        curvePts.push(rightVec);

        // Crucial: Sort strictly by X to ensure continuous flow
        curvePts.sort((a, b) => a.x - b.x);

        if (curvePts.length >= 3) {
          // Use CatmullRomCurve3 for a smooth spline through the skin points
          const backCurve = new THREE.CatmullRomCurve3(curvePts, false, 'centripetal', 0.5)
          const tubeGeo = new THREE.TubeGeometry(backCurve, 48, 0.005, 8, false)
          const tubeMat = new THREE.MeshBasicMaterial({ color: 0xff0000 })
          const tube = new THREE.Mesh(tubeGeo, tubeMat)
          measurementGroup.add(tube)
        } else {
          // Fallback to straight line
          const fallbackCurve = new THREE.LineCurve3(leftVec, rightVec)
          measurementGroup.add(new THREE.Mesh(
            new THREE.TubeGeometry(fallbackCurve, 8, 0.005, 8, false),
            new THREE.MeshBasicMaterial({ color: 0xff0000 })
          ))
        }
      } else {
        // Fallback to straight line
        const fallbackCurve = new THREE.LineCurve3(leftVec, rightVec)
        measurementGroup.add(new THREE.Mesh(
          new THREE.TubeGeometry(fallbackCurve, 8, 0.004, 8, false),
          new THREE.MeshBasicMaterial({ color: 0xff0000 })
        ))
      }

      // Landmark spheres at the keys points
      const landmarkColor = 0xffcc00
      const sphereRadius = 0.012;
      [leftVec, rightVec].forEach(pos => {
        const sphere = new THREE.Mesh(
          new THREE.SphereGeometry(sphereRadius, 12, 12),
          new THREE.MeshBasicMaterial({ color: landmarkColor })
        )
        sphere.position.copy(pos)
        measurementGroup.add(sphere)
      })
    }

    // ── 2) Chest / Bust Circumference Ring ──
    // Green ring at bust level (22% below shoulder center, same as backend)
    const leftShoulderIdx = leftAcromionIdx >= 0 ? leftAcromionIdx : findJoint('left_shoulder')
    const rightShoulderIdx = rightAcromionIdx >= 0 ? rightAcromionIdx : findJoint('right_shoulder')
    const leftHipIdx = findJoint('left_hip')
    const rightHipIdx = findJoint('right_hip')

    if (leftShoulderIdx >= 0 && rightShoulderIdx >= 0 && leftHipIdx >= 0 && rightHipIdx >= 0) {
      const ls = skel.joint_positions[leftShoulderIdx]
      const rs = skel.joint_positions[rightShoulderIdx]
      const lh = skel.joint_positions[leftHipIdx]
      const rh = skel.joint_positions[rightHipIdx]

      const shoulderCenterY = (ls[1] + rs[1]) / 2
      const hipCenterY = (lh[1] + rh[1]) / 2
      const torsoSpan = shoulderCenterY - hipCenterY
      // Match backend chest_girth_level_y = hip + 0.74 * torsoSpan (nipple line)
      const bustLevelY = hipCenterY + 0.74 * torsoSpan

      // Torso X-bounds to exclude arm vertices (match backend logic)
      const torsoXMin = Math.min(ls[0], rs[0])
      const torsoXMax = Math.max(ls[0], rs[0])
      const torsoXPad = (torsoXMax - torsoXMin) * 0.05
      const xLo = torsoXMin - torsoXPad
      const xHi = torsoXMax + torsoXPad

      // Extract cross-section vertices near bust level with adaptive tolerance
      let tolerance = 0.015
      let nearbyVerts = []
      for (let attempt = 0; attempt < 5 && nearbyVerts.length < 20; attempt++) {
        nearbyVerts = []
        for (let i = 0; i < meshData.vertices.length; i++) {
          const v = meshData.vertices[i]
          if (Math.abs(v[1] - bustLevelY) <= tolerance && v[0] >= xLo && v[0] <= xHi) {
            nearbyVerts.push({ x: v[0], z: v[2] })
          }
        }
        tolerance *= 1.5
      }

      if (nearbyVerts.length >= 12) {
        // Compute centroid
        let cx = 0, cz = 0
        nearbyVerts.forEach(p => { cx += p.x; cz += p.z })
        cx /= nearbyVerts.length
        cz /= nearbyVerts.length

        // Radial binning: divide 360° into bins, keep farthest point per bin
        const numBins = 72
        const binSize = (2 * Math.PI) / numBins
        const bins = new Array(numBins).fill(null)

        nearbyVerts.forEach(p => {
          const dx = p.x - cx
          const dz = p.z - cz
          let angle = Math.atan2(dz, dx) + Math.PI // [0, 2π]
          const binIdx = Math.min(Math.floor(angle / binSize), numBins - 1)
          const dist = Math.sqrt(dx * dx + dz * dz)

          if (bins[binIdx] === null || dist > bins[binIdx].dist) {
            bins[binIdx] = { x: p.x, z: p.z, dist }
          }
        })

        // Collect ring points from bins
        const ringPoints = []
        for (let i = 0; i < numBins; i++) {
          if (bins[i] !== null) {
            ringPoints.push(new THREE.Vector3(bins[i].x, bustLevelY, bins[i].z))
          }
        }

        if (ringPoints.length >= 8) {
          const ringCurve = new THREE.CatmullRomCurve3(ringPoints, true, 'centripetal', 0.5)
          const ringTubeGeo = new THREE.TubeGeometry(ringCurve, 96, 0.004, 8, true)
          const ringTubeMat = new THREE.MeshBasicMaterial({ color: 0x00ff88, transparent: true, opacity: 0.9 })
          const ringMesh = new THREE.Mesh(ringTubeGeo, ringTubeMat)
          measurementGroup.add(ringMesh)
        }
      }
    }

    // ── 3) Shoulder Girth Horizontal Ring ──
    // Purple ring at shoulder level
    if (leftShoulderIdx >= 0 && rightShoulderIdx >= 0) {
      const ls = skel.joint_positions[leftShoulderIdx]
      const rs = skel.joint_positions[rightShoulderIdx]

      const shoulderLevelY = (ls[1] + rs[1]) / 2

      // Torso X-bounds to exclude arm vertices (match backend logic)
      const torsoXMin = Math.min(ls[0], rs[0])
      const torsoXMax = Math.max(ls[0], rs[0])
      const torsoXPad = (torsoXMax - torsoXMin) * 0.05
      const xLo = torsoXMin - torsoXPad
      const xHi = torsoXMax + torsoXPad

      // Extract cross-section vertices near shoulder level with adaptive tolerance
      let tolerance = 0.015
      let nearbyVerts = []
      for (let attempt = 0; attempt < 5 && nearbyVerts.length < 20; attempt++) {
        nearbyVerts = []
        for (let i = 0; i < meshData.vertices.length; i++) {
          const v = meshData.vertices[i]
          if (Math.abs(v[1] - shoulderLevelY) <= tolerance && v[0] >= xLo && v[0] <= xHi) {
            nearbyVerts.push({ x: v[0], z: v[2] })
          }
        }
        tolerance *= 1.5
      }

      if (nearbyVerts.length >= 12) {
        // Compute centroid
        let cx = 0, cz = 0
        nearbyVerts.forEach(p => { cx += p.x; cz += p.z })
        cx /= nearbyVerts.length
        cz /= nearbyVerts.length

        // Radial binning: divide 360° into bins, keep farthest point per bin
        const numBins = 72
        const binSize = (2 * Math.PI) / numBins
        const bins = new Array(numBins).fill(null)

        nearbyVerts.forEach(p => {
          const dx = p.x - cx
          const dz = p.z - cz
          let angle = Math.atan2(dz, dx) + Math.PI // [0, 2π]
          const binIdx = Math.min(Math.floor(angle / binSize), numBins - 1)
          const dist = Math.sqrt(dx * dx + dz * dz)

          if (bins[binIdx] === null || dist > bins[binIdx].dist) {
            bins[binIdx] = { x: p.x, z: p.z, dist }
          }
        })

        // Collect ring points from bins
        const ringPoints = []
        for (let i = 0; i < numBins; i++) {
          if (bins[i] !== null) {
            ringPoints.push(new THREE.Vector3(bins[i].x, shoulderLevelY, bins[i].z))
          }
        }

        if (ringPoints.length >= 8) {
          const ringCurve = new THREE.CatmullRomCurve3(ringPoints, true, 'centripetal', 0.5)
          const ringTubeGeo = new THREE.TubeGeometry(ringCurve, 96, 0.004, 8, true)
          const ringTubeMat = new THREE.MeshBasicMaterial({ color: 0xaa22ff, transparent: true, opacity: 0.9 })
          const ringMesh = new THREE.Mesh(ringTubeGeo, ringTubeMat)
          measurementGroup.add(ringMesh)
        }
      }
    }

    // ── Position the measurement group the same as the person's helpers ──
    const personData = personsRef.current[selectedPerson]
    if (personData && personData.mesh) {
      measurementGroup.position.copy(personData.mesh.position)
    }

    scene.add(measurementGroup)
    measurementGroupRef.current = measurementGroup
  }, [showMeasurementLines, allRigData, selectedPerson])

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
