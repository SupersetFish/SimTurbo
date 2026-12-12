# Reviewed game script fingerprints. Regenerate with tools/refresh_compat.py.
REFERENCE = '1.130.84.1020'
CHECKS = {
    'simulation.zip': {
        'animation/posture_manifest.pyc': ('93b40773ced806acab9621ee1711d1a5f2eac4895f0ee228efedfff599bc6a51', (
            ('PostureManifestEntry.intersect', 'ff6662c719f204c84c48ae792d0ba76706ef4b075ee85ca999d4557b8605289f', 'hotpath_accel'),
        )),
        'autonomy/autonomy_component.pyc': ('6ea49c55ccb2c8ec5e0cbb3ceba0bec2797e2618b4c58a8a9410087be9216dd3', (
            ('AutonomyComponent._create_full_autonomy_alarm', '948fc8265731939247eab95bef1bbc3b8d56899209c527678297b9f1ab0fe3c3', 'autonomy_pruner frame_governor hotpath_accel npc_lod'),
        )),
        'autonomy/autonomy_modes.pyc': ('bcc1b35a848539f13080968939cdc71db5187e377ad4dc9787d52fdacaa12aef', (
            ('FullAutonomy._run_gen', '32c220dac5c02490956981d4ad999cd532072bc8d4d67a5b61f784df2b7b0fa2', 'autonomy_pruner frame_governor hotpath_accel npc_lod'),
            ('_SuperInteractionAutonomy._satisfies_active_desire', '24ad6d11b8c79796aa1cbec18833e076036fcc2e00a3949237cd0cc5bb3b4e27', 'autonomy_pruner frame_governor hotpath_accel npc_lod'),
            ('FullAutonomy._run_gen', '32c220dac5c02490956981d4ad999cd532072bc8d4d67a5b61f784df2b7b0fa2', 'autonomy_pruner frame_governor hotpath_accel npc_lod'),
        )),
        'autonomy/autonomy_object_preference_tracker.pyc': ('c0350e772aa1d22f9f532f58bf895e5d7e1c0030fdd39b392784e4af260d0f28', (
            ('AutonomyObjectPreferenceTracker.get_restricted_object', '8986c84ec1ae372e60c2563bd2f731392620fa1157715a71b4a0d17e3e4a73ed', 'autonomy_pruner frame_governor hotpath_accel npc_lod'),
        )),
        'autonomy/autonomy_request.pyc': ('c2b56fe46d693a4fbe1ebca695cf460da6e4d2b034953341de9ec02f618b0538', (
            ('AutonomyRequest.objects_to_score_gen', '40badeb352a62a824861ea9fe578437390dfbb16d959025f2f0bf04f7c4203db', 'autonomy_pruner frame_governor hotpath_accel npc_lod'),
        )),
        'broadcasters/broadcaster_service.pyc': ('77581361aefc25a103e857c55a0e0f332857c2eac10eff181689bb04faabab91', (
            ('BroadcasterService._update', '67ecaa8d3ab5e610b18c4a5eaaf944acdd4c63113c4fc90d978034ed37d75a84', 'broadcaster_accel'),
        )),
        'broadcasters/environment_score/environment_score_component.pyc': ('7a96e88e09a47abf7ddcbef2417f032f5b5098e1f49bad9197f9a26322dbac19', (
            ('EnvironmentScoreComponent.is_mood_scoring_enabled', 'f9d9d46e1cea06fb6352d0c91f78eac2dc9adb31bbc24b6580f5edf7f0b2dee5', 'env_score_accel'),
            ('EnvironmentScoreComponent.add_state_environment_score', 'cc16b75363b4cd04ff3449880ee2affbbc19c02c0e8deaf8127d9196291ffea6', 'env_score_accel'),
            ('EnvironmentScoreComponent.remove_state_environment_score', 'e8e9e6c4bad8d015c4aef87ec137f3c0bd88b4448e1c646fc82c8f812e1bac5f', 'env_score_accel'),
            ('EnvironmentScoreComponent.get_environment_score', 'aca8d34c74394b089c9b673402eb00d4bddda3290e57627a49aab5cb7acc5c31', 'env_score_accel'),
        )),
        'crafting/crafting_process.pyc': ('c50c9dc36885325feef80b720b25f20be16bedf55c727af3b3f56e2f11f6117e', (
            ('CraftingProcess.add_crafting_component_to_object', 'a740bff77dd036ab1cbdecd664d81ffb01211f260c53934b5a58ac16a948e136', 'autonomy_pruner hotpath_accel'),
        )),
        'elements.pyc': ('5f2695f47e056073431d003da29306acf8d82d1ceb8e694ce71e8f9cb88dcec8', (
            ('GeneratorElementBase.__init__', 'f665a5edb32be14574aa408379a73b042ab1144dbe7066c6899e0000a8491553', 'timeline_guard pacing_controller'),
            ('GeneratorElement.__init__', 'b7dcba3fac164f9336187736fd3f959b8ca03d98dfd07b87edfcceedbc719ea4', 'timeline_guard pacing_controller'),
        )),
        'event_testing/event_manager_service.pyc': ('b67c0dad8a7e01a5bffb3456de45ba08dfe1488074445e5b3570f4f362ac39f6', (
            ('EventManagerService._process_test_event', '2980132db5e305d1667043b8242e6ab410354628ae3d242ca6f14e46c562a53c', 'cache_accel hotpath_accel'),
        )),
        'event_testing/resolver.pyc': ('9763b9537efc226315c03a1f73571bd8247a9093bbb1d559973a4152ed860385', (
            ('Resolver.__call__', '81c60107e1619402509010f233109814dee68a330a900d86922a695e17a0e1e2', 'cache_accel hotpath_accel'),
            ('Resolver._get_participants_base', 'b086ee6b0c075b631514ffe1e4657fe5d8c309a335cb1604fadf8c0754d3dd6c', 'cache_accel hotpath_accel'),
            ('Resolver.get_particpants_shared', 'db31983cd925ae7b201cc64d2ead0749aeb537065a516bfde1e22c327169e702', 'cache_accel hotpath_accel'),
            ('DoubleObjectResolver.get_participants', 'f405b4dbe066fc8c7c6b2914e7e05ec1070078f11813fd55e46d838c878980ae', 'cache_accel hotpath_accel'),
        )),
        'event_testing/test_base.pyc': ('460dc26f62426ce6d504e00fd03825a3dce689823e999fdb2b34dae7fc978732', (
            ('BaseTest', '7dd9cef6e5235d96791116395b8282695e0702409696bad1bd3e642c4343da8c', 'cache_accel hotpath_accel'),
        )),
        'event_testing/tests.pyc': ('361be1cce05cc8e88e68ca86a0d2a39dbacf6759edd65660ccf3afcfcc043521', (
            ('CompoundTestList.run_tests', 'e5fcd6c6bdb236f44e52078e96f5a04a4026857734d800de021e37a2aed33ca4', 'cache_accel hotpath_accel'),
            ('TestSetInstance.__new__', '9ce26a4f002d195ec75bfafcf4d4f4e93ea6f878e8f55ffd3aa475485982352c', 'cache_accel hotpath_accel'),
        )),
        'filters/sim_filter_service.pyc': ('f9953de2fdcfbd5286c2ac9ea644a6500dc1c1ae894efde1034bc76f57298a93', (
            ('SimFilterService.update', '235cc65bc3ffa39852e7f0b688a2219af196b18fddf34d79b7fce449c6c43896', 'sim_filter_accel npc_lod'),
            ('_SimFilterRequest._find_sims_matching_filter', 'b8c9ad9bd94c3c224868cd5f7cd46e89909cdfb4bec9083b13daaa638600233e', 'sim_filter_accel npc_lod'),
        )),
        'households/household_object_preference_tracker.pyc': ('98bbac9d77bb1233a85d227930b7b7ccdd9243cd9f04b2b2c1ed4bd2d7b003a5', (
            ('_ZoneSpecificObjectPreferenceData.get_restricted_object', 'dffba4fa3df3e097740570f4c850aa60044aa98242fcd846cabdec5bc1a8d07b', 'autonomy_pruner hotpath_accel'),
        )),
        'interactions/aop.pyc': ('9d70ea643fc30b14e8faffe77084eb3328826399c90f01e0920f51b6728f1023', (
            ('AffordanceObjectPair.__init__', '57ea99942a7c2af17f38f391d7aec7f2eb5816d023060dae9a8468703266f35e', 'hotpath_accel'),
        )),
        'interactions/base/interaction.pyc': ('82a8c3140abfbf69bc76ef1718b48c69a1d75912941cdf0da95c1181384b9a30', (
            ('Interaction.commodity_flags', 'c63dc82dd21148985816229b8fd61f00693e26d9a1a9026d1691d968945f4305', 'hotpath_accel'),
            ('Interaction.is_affordance_available', 'db7fbdd7f782f753c19762ab7aff421f14507a986ffa1e13971118eba7090f50', 'hotpath_accel'),
        )),
        'interactions/base/super_interaction.pyc': ('a21d8925771054201fa3023ff4144abdc0aba4bdc028f35ec7c98ce8ce0d706e', (
            ('SuperInteraction.potential_interactions', '4c0128859097fa7379b9a0bf7eef69e342ab476a628f991589e38f33022957d9', 'hotpath_accel'),
            ('SuperInteraction.generate_aop', 'c7d0248ad44ce3ddc7a4ccb9a8ebf487bceb395dc488a9398425277040a9e5bd', 'hotpath_accel'),
            ('SuperInteraction._can_rally', 'c3749bf8bd75ff0531bdd7e811e43d8bbae9ec8a3e7e0dde1795a5ade3ac1a6a', 'hotpath_accel'),
        )),
        'objects/base_object.pyc': ('3492426ef03efc632b9a407d017513da2a192596ec385245b4aee547ea35f6a8', (
            ('BaseObject.ref', 'a905ccb7722ea0ac55d3be065baddf9e5a392181382ff955bc6c05da8391b388', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/client_object_mixin.pyc': ('88080007412e69eb1c4965a70c1285b8bdf16be5c135d2cd73ed2effe511ba4f', (
            ('ClientObjectMixin.on_parent_change', '842ae33333a460380da8515a397dad4fd6a8351e6a4eb8c8cd813beedc6514f3', 'autonomy_pruner hotpath_accel'),
            ('ClientObjectMixin._add_child', '9c2ba39cc77cdc608d5a108724259da146c5ce7444ee29a593dd6e3fa13f67f8', 'autonomy_pruner hotpath_accel'),
            ('ClientObjectMixin._remove_child', 'cf997ad4c7c980a1bfbc53b5de5b7c962d6cbfb76fa06436ca4258689c544f64', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/components/__init__.pyc': ('79d526a334f37814d5b1965476707f11f4c8b725accc816ab00646a5bd37b9d4', (
            ('ComponentMetaclass.__new__', 'c40db6e427c0e2bc6848daf0ef396df1ea3e427e2d4a479f89f22fcdd53e0ce2', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/components/crafting_component.pyc': ('7c56f346e75cfe8d19d198f2d62da44d8fefa186be002b47b6c22f2201bae7c9', (
            ('CraftingComponent.on_mutated', 'e7eecef2ee23adc829b0a1ddd744f55d8e91e2e47ce3de5be34201b86974e99d', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/components/inventory.pyc': ('e4b072af895ee76ce0ef8e30653e7bdd94cfc21d28445c8e0753884af082dc54', (
            ('InventoryComponent.system_add_object', '019b0a046d7dd2b125cc91ba298ae29685a99c5b2f5f293048fd85321e587f40', 'autonomy_pruner hotpath_accel'),
            ('InventoryComponent.on_object_removed', '4c8d30d75b20b875239fb3606604ab6adab42acb08bdd902219db471bc9fae03', 'autonomy_pruner hotpath_accel'),
            ('InventoryComponent.on_object_inserted', '5d3602081e6aff2b049c1381ae38e23ec6436e6b58b05b951a57072ce3592c84', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/components/ownable_component.pyc': ('37675f87eb208fa4f56a005884df076fa5e5f0e7c842c1493aa29d10b48fdbc1', (
            ('OwnableComponent.update_sim_ownership', 'aea4e6d3f3aa265c4de98ca3f292d7b9ffcf034e4d683af916e9c52e729e8bd2', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/components/state.pyc': ('cb98d52fb0edda3c5f3b4afafad14fb516ef20643c97af70b54af2a77aa8b757', (
            ('StateComponent.set_state', 'b097e76e1fde4dba6926af044a5e75ce920cd4c3383f55718cfef605604b19eb', 'autonomy_pruner hotpath_accel'),
            ('StateComponent._trigger_on_state_changed', '07ad7f6a55d2f696a75c9c387f4827efd9dac7b29983b1d076015ea5f0018ae7', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/components/tooltip_component.pyc': ('da5e6d89b6a7f9ffa6dd15e734b30cdc8cc32fd28ed73e0231446c2897f52ad2', (
            ('TooltipComponent.update_object_tooltip', '611f16b004fb414b50c603710ae428a34febe6d35e19c596f62df39fe15f962c', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/definition.pyc': ('ad9b216ce9a7713e01bbac3b53e443b8823bc50fcc6206022fa9f4a3d9e57509', (
            ('Definition.has_build_buy_tag', '5743afb8c5f43a201fe533245793333df138f583e1d68ca6f12d2232068870ea', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/game_object.pyc': ('8983ac6fac72bb721ae883f282743e39c8578ad84bc1d8f725a54cd528534887', (
            ('GameObject.on_location_changed', '0f44edcc10cec3a531de305e6c093d63c1e09499c8eb17010bb32f044fdb3f96', 'autonomy_pruner hotpath_accel'),
            ('GameObject.may_reserve', 'd454d8bd17492f82ef92bc5ad1974092ba7e74b35c9afd2f6da810b332714b92', 'reservation_accel autonomy_pruner'),
        )),
        'objects/object_manager.pyc': ('488fa1be66440ffca6559e113ce78d15f0fcf746bc44d5d6c6f4e3f712df1357', (
            ('ObjectManager.remove', 'c04d78cc0a0bf7724fb0153373767329e0ded590dd64833ba52462394b456c23', 'autonomy_pruner hotpath_accel'),
        )),
        'objects/script_object.pyc': ('4c8bb35ff5e8644c9f493cca3fa36b31fc321becf65d17f10590b1ffbc95f47e', (
            ('ScriptObject.super_affordances', '6d6ed773e13ce93c86b57147fb2c9bf266f26b5a850535c76e8583d977bcf77f', 'autonomy_pruner hotpath_accel'),
            ('ScriptObject.add_dynamic_commodity_flags', 'dc72e7769269125532e37f4780b7306e5c698514749e94ca5cab351a067d4a31', 'autonomy_pruner hotpath_accel'),
            ('ScriptObject.remove_dynamic_commodity_flags', '7b31b05974db393bdaecf5593cac0ba5ac16f19a9f36e11664aa3931d0876ae4', 'autonomy_pruner hotpath_accel'),
        )),
        'postures/posture.pyc': ('8711f7f21304f258e76795570ea58d747ee1b92507c914d64a5256a38a2a8ab7', (
            ('Posture.is_valid_target', 'ec821cfe2aa54b0006313c913b14b343e75c6b07b6f5f38cfe268fa1aa17e150', 'hotpath_accel'),
            ('Posture.is_valid_transition', '76e76fa83c3bd8363b6d0b1b0f82a4ef5c87f92b27df9c380ad3cf2bbc8896fc', 'hotpath_accel'),
        )),
        'postures/posture_graph.pyc': ('7434bfd4f5244a603627076b085bf6c17b70e124483a5280313db0f5b38b6c09', (
            ('PostureGraphService.get_segmented_paths', '2cc1f640a1ff6090aa8f95cfd10064f2d81c9f22c509ba4265201c1b7fb02d2b', 'posture_graph_accel'),
            ('_shortest_path_gen', '5a10ecc21b2755c5ccf73a3b7a2190a786c5393c6d0b1404e39c39c137f983c8', 'posture_graph_accel'),
            ('PostureGraphService._right_path_gen', 'a152de12ed627c18033e32c83dede31bf1f95e330d1d8d4de0059df685ac9070', 'posture_graph_accel'),
            ('PostureGraphService._left_path_gen', '6621c46e377509453bf79d8070fe5c3d68507f62dc77cdb61869a7c5b70d83ce', 'posture_graph_accel'),
            ('PostureGraphService._get_destination_locations_for_estimate', '65c2b55725f604a13b4d9d923fb9a1fce89bc56eaf939980c61a37937165a0a8', 'posture_graph_accel'),
            ('DistanceEstimator.__init__', '7e6fc97491defe777eb57e4193dbae9ec7166693519b7217ee94dc3edf198ec2', 'posture_graph_accel'),
        )),
        'postures/posture_scoring.pyc': ('f8e3e1b46aae9de942446fff9ab357a79cc152c8fab1b54f262474e094effc22', (
            ('PostureScoring.build_relationship_bonuses', 'eb6b58a35779b7923cda62c45d780f499271b64e69d9f524d813e20fc08f1b6d', 'posture_cache'),
            ('TunableSimAffinityPostureScoringData.__init__', '59773a1a39a589c127dfb57e0b5ea04fdabd1ab75e4c7d78fe7669a620724713', 'posture_cache'),
        )),
        'postures/posture_specs.pyc': ('b5f4baf9f50f73df19799f9adb0af6e6c0189af788e3a8cd271e9e517584c584', (
            ('PostureOperationBodyTransition.validate', '4c6057b6550d9c1235bb743f5f94bf0604bc6c50790979f401f5802217aadd4e', 'hotpath_accel'),
        )),
        'reservation/reservation_mixin.pyc': ('712ed1d453a25bb89a4c90df6b10674ecc54fee0febe45370c794bd4700ef2eb', (
            ('ReservationMixin.add_reservation_handler', 'cd481ae02d2e1baa5dea2b5d45145c40bc25eee035e2c9b8638308c813bb380d', 'reservation_accel autonomy_pruner'),
            ('ReservationMixin.remove_reservation_handler', 'd70469dc081cf9d426823232b5930f4a63768a51220e9df92a8a991c77a4fb45', 'reservation_accel autonomy_pruner'),
            ('ReservationMixin.may_reserve', 'c8c56a103b7eedc2e364ee4684138a4a7551fc551508c695fd9148c7444f86fa', 'reservation_accel autonomy_pruner'),
            ('ReservationMixin.self_or_part_in_use', '3b0c0d6f18f9f0cf4e13689b233b87937db90f7ebdb91882fa3505f11ff29f40', 'reservation_accel autonomy_pruner'),
        )),
        'scheduling.pyc': ('0d1a84542d4235d1f751a195a88b8f482a2365710409fb1d208561185efa6044', (
            ('Timeline.simulate', '0ca41f157b989d5fcf363298948355733537ad0a55458f3ea089d072449cda15', 'timeline_guard pacing_controller'),
            ('Timeline.hard_stop', 'd58b5cbfad0ba5450000553b518f4ba0b087ba32019c2cfd401837bd60817877', 'timeline_guard pacing_controller'),
        )),
        'sims/sim.pyc': ('395adbaf88d394c6a9a635569241db46705e5fd04302c6d74964e4c953314c15', (
            ('Sim.sim_info', 'cdadcf75d0f4a954414190f66341db3883da35916bd234046d5f97be544bced1', 'autonomy_pruner hotpath_accel'),
            ('Sim.push_super_affordance', 'a351ad62aa6d8931242c0c6ff2aa11967a72c25bdde46d8e5b6ca5b3cd9a428e', 'timeline_guard pacing_controller'),
            ('Sim.is_object_scoring_preferred', '472da806b55f861f20a95e52de8bd3e4ba123943b55c79de74bcf1be3d17c6bd', 'autonomy_pruner hotpath_accel'),
            ('Sim.is_object_use_preferred', '0b480dd357dd1ea35d0da59201725389c54725a0dff1e4e3e6fb49e90c8a7cb2', 'autonomy_pruner hotpath_accel'),
        )),
        'sims/sim_info_base_wrapper.pyc': ('2108a7c527f7252e4639219f8ea24528a4e04a72882c5df0f3e2d045b358c596', (
            ('SimInfoBaseWrapper.age', '66eace38cae943d64d80f4f2694f0c78903eb56c7a8663bc607ff24637cbf238', 'autonomy_pruner hotpath_accel'),
        )),
        'sims/sim_info_mixin.pyc': ('eea64911ca600288b5cdbadc8e5640e5a2b3a63870e7a73300d93c0ca95267ed', (
            ('HasSimInfoBasicMixin.species', '880b8450e56c37d7fd3d0fbb53dd8a0bf9c7e6e2240faf0d7fb0e1a4f23e0db3', 'autonomy_pruner hotpath_accel'),
            ('HasSimInfoBasicMixin.age', '986ac8ba1efb2d6562526aad0dc22b790d8269fdbc3a7f471e54baa29e7ac8d3', 'autonomy_pruner hotpath_accel'),
        )),
        'sims/sim_spawner_service.pyc': ('6c2d4c5fd8e836528d3a8467cb046f5f1c1832442ba57e982b85a1ef0aa3f75e', (
            ('SimSpawnerService.update', 'bd5a71bf799c5d7297257819290c5b23386081fbe0b17a59b1e0ce40e34168f6', 'npc_lod'),
        )),
        'situations/situation_manager.pyc': ('f7eff61245670b1b23ef6cabba118eeedf09cbe9fad153ff15c42a478ece90b0', (
            ('SituationManager.update', '7918f5eadc8e817141e3a44b1b9d6010ee304b2f9780e16cf22dc05b8a8b6b8e', 'npc_lod'),
        )),
        'time_service.pyc': ('88d182cdf3ca257a240f378af310d8a05a93339b4054d2b281157bde0ebeb370', (
            ('TimeService.update', 'a0dbee48922b36cf1b07c2b8abcc17a4c8ae773a1557bee353ea511378c6d12a', 'timeline_guard pacing_controller'),
        )),
        'zone.pyc': ('6fdf0774a242904efd76807a942e20694917bf76311546cb15fc26c2ee3cc5f1', (
            ('Zone.update', 'f5bda4ae8955673158b220e62c9cda083048c5c402737b3aaa3f5a7dd4802938', 'ALL'),
            ('Zone.on_remove', 'a764796c3be79a00eea43d891490c10338193af497cfec2aa76c65ec120121e0', 'ALL'),
            ('Zone.on_build_buy_exit', 'c25f15c207a2f7e3f70758abb3ec3357e4f1e0fdf54b2f75fd69d73724880163', 'ALL'),
            ('Zone.do_zone_spin_up', '9685b9a559504621e552b09092540b6b5a71a457325afb4b964de3013fea8cfd', 'ALL'),
        )),
    },
    'core.zip': {
        'algos.pyc': ('439d1b467532158f5f0a4decb9347bc8db4f1e59747e65c3fa50710a5daeeaa1', (
            ('shortest_path_gen', '831fe864dff14ee7ddeb77e8145fe0cd281823d98e85c935e3fe9ea01364e6bd', 'posture_graph_accel'),
            ('Path.__init__', '6ea2b9a3223bd8feb029f0fd6ac168cef810626685374c68b3712375ddd830d9', 'posture_graph_accel'),
        )),
        'caches.pyc': ('1f1b7062b81617024db06672c44e50a70f3f1db28e15cf2312beaa70c03fd6d4', (
            ('clear_all_caches', '5b20404bca207cf3b639d4b203aad2d2838c81426b012cf219132da1356ed0c0', 'cache_accel hotpath_accel posture_cache'),
            ('BarebonesCache.__missing__', '80c7b894a22a784b26f2f1593f9f758a5e1aab250bc28b655adcde23d1dda661', 'cache_accel hotpath_accel posture_cache'),
        )),
        'sims4/callback_utils.pyc': ('cc8e7068a7c98c8ab0bd53d4d7ffe4b60989e8fc22c7d7b0e46b94d711053093', (
            ('CallableTestList.__call__', '6501aa40ed276942b083a43a8b014a3f612f8afc44fd399fa8b2c935e5f5c777', 'hotpath_accel'),
            ('protected_callback.__new__', 'dacf88bf12c6853f548632aac7f26792c994cbee71befc6aa1fc012fe2167b5b', 'hotpath_accel'),
        )),
        'sims4/collections.pyc': ('97f4f64b661fcd274de810eb7dcd86e72af9d4f54283880b4773a22414812380', (
            ('enumdict.items', 'd80c4aa379456b7c7593e1725fc4cf66bbb5be22f1bf426e11d05d6cf28a14d7', 'hotpath_accel'),
            ('enumdict.__contains__', '40fe1662c59f66479e8e6f761a48de37972a55afb2a5d7274465880623144d9d', 'hotpath_accel'),
        )),
        'sims4/math.pyc': ('aa35627db725d84920ef7521b55b679758ec10ddee4df006bfb1a8532914a0f4', (
            ('LinearCurve.get', '1eb73cf422cabf202e3763019ceb68a24b2f364e578af3d50d1c85e385993830', 'hotpath_accel'),
        )),
        'sims4/utils.pyc': ('2f9acf80dfae9d7f0f4a1414dd7f34828304da2a4f3b1c905df0aac99eca444c', (
            ('classproperty.__get__', '62298d3cfa2d66ca00925443d3e5e2c0a1a27414405bd5b948791b2577fa9063', 'hotpath_accel'),
        )),
        'uid.pyc': ('dcd0284304a2569c24dbd56af69195bc9129eb0301d38ecf637e3cf09ed25ca4', (
            ('UniqueIdGenerator.__init__', 'e5813f80e58ebb8865a90f7def521b0c248aaaeff4a9c237ec4f00278abc35ae', 'hotpath_accel'),
        )),
    },
}
