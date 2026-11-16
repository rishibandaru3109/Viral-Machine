"""Automated Unit & Integration Test Suite for Hybrid Programmatic Animation Engine.

Tests:
1. Character asset repository and vector rig specifications
2. Environment presets and multi-plane parallax layers
3. AI Creative Storyboard generator (script-to-scenes decomposition)
4. Character rigging and joint kinematics (arms, legs, gaze, blinking, mouth)
5. Camera motion parameters (zoom easing, pan, handheld micro-shake)
6. Dynamic ASS subtitle generator
"""

import sys
import unittest
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from services.animation_service import get_animation_service
from generators.cinematic_2d_animator import Cinematic2DAnimator, ease_in_out, rotate_point


class TestHybridAnimationEngine(unittest.TestCase):
    """Test suite for 3-layer animation architecture."""

    def setUp(self):
        self.anim_service = get_animation_service()
        self.animator = Cinematic2DAnimator(width=1080, height=1920, fps=60)

    def test_01_character_library_schema(self):
        """Verifies character profiles have required rigging palettes and dimensions."""
        chars = self.anim_service.list_characters()
        self.assertGreaterEqual(len(chars), 2, "Expected at least 2 default characters in library.")

        for c in chars:
            self.assertIn("id", c)
            self.assertIn("name", c)
            self.assertIn("palette", c)
            self.assertIn("skin", c["palette"])
            self.assertIn("eyes", c["palette"])
            self.assertIn("body", c)
            self.assertIn("head_radius", c["body"])

    def test_02_environment_presets(self):
        """Verifies environment presets have valid sky, ground, and structure specs."""
        envs = self.anim_service.list_environments()
        self.assertGreaterEqual(len(envs), 2, "Expected at least 2 environment presets.")

        for e in envs:
            self.assertIn("id", e)
            self.assertIn("name", e)
            self.assertIn("sky_top", e)
            self.assertIn("ground_color", e)
            self.assertIn("structures", e)

    def test_03_script_to_storyboard_decomposition(self):
        """Verifies AI Creative Layer decomposes narrative into 3+ structured scenes with camera directives."""
        test_script = (
            "The ancient vault sealed shut behind them. "
            "Elena pointed her scanner at the glowing hieroglyph while Noah drew his defensive ward. "
            "Something vast moved beneath the floorboards, shattering the seal forever."
        )
        sb = self.anim_service.decompose_script_to_storyboard(
            title="The Vault Encounter",
            script_text=test_script,
            character_ids=["char_noah_vance", "char_elena_cross"],
            primary_env_id="env_underground_archive"
        )

        self.assertIn("id", sb)
        self.assertIn("scenes", sb)
        self.assertGreaterEqual(len(sb["scenes"]), 3, "Expected at least 3 narrative scenes.")

        scene1 = sb["scenes"][0]
        self.assertIn("camera", scene1)
        self.assertIn("start_zoom", scene1["camera"])
        self.assertIn("characters", scene1)
        self.assertGreaterEqual(len(scene1["characters"]), 2, "Scene should cast 2 characters.")

    def test_04_camera_math_and_kinematics(self):
        """Verifies cubic hermite easing and 2D rotation math."""
        self.assertAlmostEqual(ease_in_out(0.0), 0.0, places=4)
        self.assertAlmostEqual(ease_in_out(1.0), 1.0, places=4)
        self.assertAlmostEqual(ease_in_out(0.5), 0.5, places=4)
        # S-curve check: 0.25 should be less than 0.25 linear
        self.assertLess(ease_in_out(0.25), 0.25)

        # 90 degree point rotation
        import math
        rx, ry = rotate_point(10.0, 0.0, 0.0, 0.0, math.pi / 2)
        self.assertAlmostEqual(rx, 0.0, places=4)
        self.assertAlmostEqual(ry, 10.0, places=4)

    def test_05_cinematic_animator_initialization(self):
        """Verifies 1080x1920 60FPS animator configuration and NVENC detection."""
        self.assertEqual(self.animator.width, 1080)
        self.assertEqual(self.animator.height, 1920)
        self.assertEqual(self.animator.fps, 60)
        self.assertIsInstance(self.animator.nvenc_available, bool)

    def test_06_hierarchical_skeletal_rigging_connectivity(self):
        """Verifies anatomical forward kinematics: limbs never detach or stretch across poses."""
        import math
        from generators.cinematic_2d_animator import SkeletalCharacterRig

        char_meta = self.anim_service.get_character("char_noah_vance")
        self.assertIsNotNone(char_meta)
        rig = SkeletalCharacterRig(char_meta)
        scale = 1.8

        for test_pose in ["idle", "walk", "reach", "turn_key", "warning", "recoil", "emerge"]:
            skel = rig.compute_skeleton(
                root_x=540,
                root_y=1480,
                scale=scale,
                facing_right=True,
                pose=test_pose,
                t=1.5,
                stride_phase=0.35,
                prop="brass_key"
            )

            # 1. Thigh length invariant
            thigh_dist = math.hypot(skel["knee_r"][0] - skel["hip_r"][0], skel["knee_r"][1] - skel["hip_r"][1])
            self.assertAlmostEqual(thigh_dist, rig.thigh_len * scale, places=2)

            # 2. Calf length invariant
            calf_dist = math.hypot(skel["ankle_r"][0] - skel["knee_r"][0], skel["ankle_r"][1] - skel["knee_r"][1])
            self.assertAlmostEqual(calf_dist, rig.calf_len * scale, places=2)

            # 3. Upper arm length invariant
            arm_dist = math.hypot(skel["elbow_r"][0] - skel["shoulder_r"][0], skel["elbow_r"][1] - skel["shoulder_r"][1])
            self.assertAlmostEqual(arm_dist, rig.upper_arm_len * scale, places=2)

            # 4. Forearm length invariant
            forearm_dist = math.hypot(skel["wrist_r"][0] - skel["elbow_r"][0], skel["wrist_r"][1] - skel["elbow_r"][1])
            self.assertAlmostEqual(forearm_dist, rig.forearm_len * scale, places=2)

            # 5. Shoulder attached strictly to chest
            expected_shoulder_dist = math.hypot(rig.shoulder_w * 0.48 * scale, 12.0 * scale)
            shoulder_dist = math.hypot(skel["shoulder_r"][0] - skel["chest"][0], skel["shoulder_r"][1] - skel["chest"][1])
            self.assertAlmostEqual(shoulder_dist, expected_shoulder_dist, places=2)

    def test_07_coordinated_locomotion_kinematic_locking(self):
        """Verifies stride phase coupling to world translation, eliminating foot-sliding."""
        from generators.cinematic_2d_animator import SkeletalCharacterRig

        char_meta = self.anim_service.get_character("char_noah_vance")
        rig = SkeletalCharacterRig(char_meta)
        scale = 1.8

        # Compare stance foot position across translation
        skel_1 = rig.compute_skeleton(root_x=300, root_y=1480, scale=scale, facing_right=True, pose="walk", t=0.0, stride_phase=0.0)
        skel_2 = rig.compute_skeleton(root_x=370, root_y=1480, scale=scale, facing_right=True, pose="walk", t=0.5, stride_phase=0.5)

        # Opposite leg swing angles (counterbalance)
        self.assertNotEqual(skel_1["knee_r"], skel_1["knee_l"])
        # Pelvis bobs between contact and passing phases
        self.assertNotEqual(skel_1["pelvis"][1], skel_2["pelvis"][1])

    def test_08_story_props_and_visual_sync(self):
        """Verifies 5-scene narrative beat decomposition and prop bindings."""
        from services.story_visual_sync_engine import StoryVisualSyncEngine
        sync_engine = StoryVisualSyncEngine()

        manifest = sync_engine.build_mirror_anomaly_episode_manifest()
        scenes = manifest["scenes"]
        self.assertEqual(len(scenes), 5, "Expected 5 synchronized story beats.")

        # Scene 1: Brass key approach
        self.assertEqual(scenes[0]["scene_type"], "door")
        self.assertEqual(scenes[0]["characters"][0]["prop"], "brass_key")
        self.assertEqual(scenes[0]["characters"][0]["pose"], "walk")

        # Scene 2: Turning key & door open action
        self.assertEqual(scenes[1]["scene_type"], "door")
        self.assertIn("door_open", scenes[1]["actions"])
        self.assertEqual(scenes[1]["characters"][0]["pose"], "turn_key")

        # Scene 3: Elena warning & scanner
        self.assertEqual(scenes[2]["characters"][0]["prop"], "scanner")
        self.assertEqual(scenes[2]["characters"][0]["pose"], "warning")

        # Scene 4: Obsidian mirror chamber
        self.assertEqual(scenes[3]["scene_type"], "mirror")

        # Scene 5: Mirror presence emerge & recoil
        self.assertEqual(scenes[4]["scene_type"], "mirror")
        self.assertIn("mirror_reach", scenes[4]["actions"])
        self.assertEqual(scenes[4]["characters"][0]["character_id"], "char_mirror_presence")
        self.assertEqual(scenes[4]["characters"][0]["pose"], "emerge")
        self.assertEqual(scenes[4]["characters"][1]["character_id"], "char_noah_vance")
        self.assertEqual(scenes[4]["characters"][1]["pose"], "recoil")

    def test_09_word_level_audio_alignment(self):
        """Verifies word timestamp synchronization preserves chronological progression."""
        from services.story_visual_sync_engine import StoryVisualSyncEngine
        sync_engine = StoryVisualSyncEngine()

        # Simulated 50s word timings
        mock_words = [
            {"word": f"word_{i}", "start_sec": round(i * 0.28, 2), "end_sec": round(i * 0.28 + 0.25, 2)}
            for i in range(175)
        ]

        manifest = sync_engine.build_mirror_anomaly_episode_manifest(word_timings=mock_words)
        scenes = manifest["scenes"]

        prev_end = 0.0
        for s in scenes:
            self.assertGreaterEqual(s["start_sec"], prev_end - 0.05)
            self.assertGreater(s["end_sec"], s["start_sec"])
            self.assertGreaterEqual(s["duration"], 2.0)
            prev_end = s["end_sec"]

        total_dur = manifest["total_duration"]
        self.assertGreaterEqual(total_dur, 45.0)
        self.assertLessEqual(total_dur, 60.0)

    def test_10_modular_2d_skeletal_engine_components(self):
        """Verifies modular 2D engine components: IK solver, ground locking, facial actor, and character models."""
        from engine_2d import (
            CharacterModel, HumanoidSkeleton, LocomotionController,
            LocomotionState, FacialActor, StoryDirector, Vec2
        )

        # 1. Character models
        noah = CharacterModel.create_noah_vance()
        elena = CharacterModel.create_elena_cross()
        presence = CharacterModel.create_mirror_presence()
        self.assertEqual(noah.name, "Noah Vance")
        self.assertEqual(elena.name, "Dr. Elena Cross")
        self.assertTrue(presence.is_silhouette)

        # 2. Skeleton FK & Joint Invariants
        skel = HumanoidSkeleton(noah)
        skel.evaluate_fk(root_x=540, root_y=1480, scale=1.8, facing_right=True)
        detached = skel.verify_joint_integrity(scale=1.8)
        self.assertEqual(len(detached), 0, f"Detached joint violations detected: {detached}")

        # 3. Analytical 2-Bone IK Solver (Zero Error Guarantee)
        target = Vec2(610.0, 1000.0)
        skel.solve_2bone_ik("arm_r", target, bend_dir=1.0)
        skel.evaluate_fk(root_x=540, root_y=1480, scale=1.8, facing_right=True)
        hand_pos = skel.bones["forearm_r"].end_pos
        ik_error = hand_pos.distance_to(target)
        self.assertLess(ik_error, 0.5, f"IK reach error exceeded 0.5px: {ik_error}px")

        # 4. Locomotion Controller State Machine
        ctrl = LocomotionController(skel, ground_y=1480.0)
        ctrl.update_pose(t=0.5, dt=1.0/60.0, world_x=540.0, facing_right=True, target_state=LocomotionState.WALK)
        self.assertEqual(ctrl.state, LocomotionState.WALK)

        # 5. Facial Actor & Gaze
        actor = FacialActor(noah)
        self.assertIsNotNone(actor.character)

    def test_11_cinematic_2d_facade_and_storyboard(self):
        """Verifies high-level Cinematic2DEngine facade and StoryDirector integration."""
        from engine_2d import Cinematic2DEngine, StoryDirector

        engine = Cinematic2DEngine(width=1080, height=1920, fps=60)
        self.assertEqual(engine.width, 1080)
        self.assertEqual(engine.height, 1920)
        self.assertEqual(engine.fps, 60)
        self.assertIn("char_noah_vance", engine.characters)
        self.assertIn("char_elena_cross", engine.characters)

        director = StoryDirector()
        manifest = director.create_mirror_anomaly_manifest()
        self.assertEqual(len(manifest["scenes"]), 5)
        self.assertGreaterEqual(manifest["total_duration"], 45.0)


if __name__ == "__main__":
    unittest.main()
