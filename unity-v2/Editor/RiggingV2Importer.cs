using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using SpriteLab.RiggingV1;
using SpriteLab.RiggingV2;
using UnityEditor;
using UnityEditor.U2D.Sprites;
using UnityEngine;
using UnityEngine.U2D;
using UnityEngine.U2D.Animation;
using UnityEngine.UI;

namespace SpriteLab.RiggingV2.Editor
{
    public static class RiggingV2Importer
    {
        private static float PixelsPerUnit = 100f;

        [Serializable] private sealed class Manifest { public CanvasInfo canvas; public Part[] parts; public Expression[] expressions; public string[] layerOrder; public float unityPixelsPerUnit; }
        [Serializable] private sealed class CanvasInfo { public int width; public int height; }
        [Serializable] private class LayerRecord { public string id; public string file; public int left; public int top; public int width; public int height; }
        [Serializable] private sealed class Part : LayerRecord { public string runtimeName; }
        [Serializable] private sealed class Expression : LayerRecord { public string side; public string fade; public string variantOf; }
        [Serializable] private sealed class RigData { public int sourceRevision; public BoneRecord[] bones; public MeshSettings mesh; public string[] warnings; public LayerMesh[] layerMeshes; public RiggingV2AnimationBuilder.ClipRecord[] animations; }
        [Serializable] private sealed class LayerMesh { public string layerKey; public SkinVertex[] vertices; public int[] indices; }
        [Serializable] private sealed class SkinVertex { public float x; public float y; public int[] boneIndices; public float[] weights; }
        [Serializable] private sealed class BoneRecord { public string name; public string parent; public float x; public float y; public float length; }
        [Serializable] private sealed class MeshSettings { public int columns = 5; public int rows = 5; public int maxInfluences = 2; }

        [MenuItem("Tools/Sprite Lab/Import Rigging V2 ZIP")]
        public static void ImportZip()
        {
            var zipPath = EditorUtility.OpenFilePanel("Rigging V2 ZIP 선택", "", "zip");
            if (string.IsNullOrEmpty(zipPath)) return;
            try
            {
                var prefabPath = ImportZipAtPath(zipPath);
                Selection.activeObject = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
                EditorGUIUtility.PingObject(Selection.activeObject);
                Debug.Log("Rigging V2 prefab 생성: " + prefabPath);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                EditorUtility.DisplayDialog("Rigging V2 가져오기 실패", error.Message, "확인");
            }
        }

        public static string ImportZipAtPath(string zipPath)
        {
            if (string.IsNullOrWhiteSpace(zipPath) || !File.Exists(zipPath))
                throw new FileNotFoundException("Rigging V2 ZIP을 찾을 수 없습니다.", zipPath);
            var folderName = Sanitize(Path.GetFileNameWithoutExtension(zipPath)) + "_" + DateTime.Now.ToString("yyyyMMdd_HHmmss");
            var assetRoot = "Assets/RiggingV2/Imported/" + folderName;
            var diskRoot = Path.GetFullPath(assetRoot);
            Directory.CreateDirectory(diskRoot);
            ExtractAllowedFiles(zipPath, diskRoot);
            return ImportExtractedFolder(assetRoot);
        }

        // 이미 압축을 푼 가져오기 폴더를 그 자리에서 다시 가져온다(임포터 개선 반영용).
        // 같은 경로에 프리팹을 다시 저장하므로 GUID가 유지되어 씬의 참조와 인스턴스 설정이 보존된다.
        [MenuItem("Tools/Sprite Lab/Reimport Selected Rigging V2 Folder")]
        public static void ReimportSelectedFolder()
        {
            var assetRoot = AssetDatabase.GetAssetPath(Selection.activeObject);
            if (string.IsNullOrEmpty(assetRoot) || !AssetDatabase.IsValidFolder(assetRoot) || !File.Exists(Path.Combine(Path.GetFullPath(assetRoot), "rig-v2.json")))
            {
                EditorUtility.DisplayDialog("Rigging V2 다시 가져오기", "rig-v2.json이 있는 가져오기 폴더를 Project 창에서 선택하세요.", "확인");
                return;
            }
            Debug.Log("Rigging V2 prefab 다시 생성: " + ImportExtractedFolder(assetRoot));
        }

        public static string ImportExtractedFolder(string assetRoot)
        {
            var diskRoot = Path.GetFullPath(assetRoot);
            var manifest = JsonUtility.FromJson<Manifest>(File.ReadAllText(Path.Combine(diskRoot, "manifest.json")));
            var rig = JsonUtility.FromJson<RigData>(File.ReadAllText(Path.Combine(diskRoot, "rig-v2.json")));
            if (manifest == null || manifest.canvas == null || manifest.parts == null || rig == null || rig.bones == null || rig.bones.Length < 5)
                throw new InvalidDataException("V2 manifest 형식이 올바르지 않습니다.");
            PixelsPerUnit = manifest.unityPixelsPerUnit > 0f ? manifest.unityPixelsPerUnit : 100f;
            AddHairBones(manifest, rig);

            foreach (var part in manifest.parts)
                ConfigureTexture(assetRoot + "/" + part.file, part, rig);
            foreach (var expression in manifest.expressions ?? Array.Empty<Expression>())
                ConfigurePlainTexture(assetRoot + "/" + expression.file);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            return BuildPrefab(assetRoot, manifest, rig);
        }

        private static void ExtractAllowedFiles(string zipPath, string diskRoot)
        {
            var rootWithSeparator = diskRoot.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            using var archive = ZipFile.OpenRead(zipPath);
            foreach (var entry in archive.Entries)
            {
                var normalized = entry.FullName.Replace('\\', '/');
                if (!(normalized == "manifest.json" || normalized == "rig-v2.json" || normalized.StartsWith("layers/") || normalized.StartsWith("expressions/")))
                    continue;
                var target = Path.GetFullPath(Path.Combine(diskRoot, normalized.Replace('/', Path.DirectorySeparatorChar)));
                if (!target.StartsWith(rootWithSeparator, StringComparison.OrdinalIgnoreCase) && target != diskRoot)
                    throw new InvalidDataException("ZIP 경로가 출력 폴더를 벗어납니다.");
                if (string.IsNullOrEmpty(entry.Name)) { Directory.CreateDirectory(target); continue; }
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                entry.ExtractToFile(target, true);
            }
        }

        private static void ConfigurePlainTexture(string assetPath)
        {
            AssetDatabase.ImportAsset(assetPath, ImportAssetOptions.ForceSynchronousImport);
            var importer = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (!importer) throw new InvalidDataException("Sprite를 가져올 수 없습니다: " + assetPath);
            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            importer.spritePixelsPerUnit = PixelsPerUnit;
            importer.alphaIsTransparency = true;
            importer.mipmapEnabled = false;
            importer.maxTextureSize = 8192;
            var settings = new TextureImporterSettings();
            importer.ReadTextureSettings(settings);
            settings.spriteAlignment = (int)SpriteAlignment.Center;
            settings.spritePivot = new Vector2(0.5f, 0.5f);
            settings.spriteMeshType = SpriteMeshType.FullRect;
            importer.SetTextureSettings(settings);
            importer.SaveAndReimport();
        }

        private static void ConfigureTexture(string assetPath, Part part, RigData rig)
        {
            ConfigurePlainTexture(assetPath);
            var importer = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            var factory = new SpriteDataProviderFactories();
            factory.Init();
            var provider = factory.GetSpriteEditorDataProviderFromObject(importer);
            provider.InitSpriteEditorDataProvider();
            var spriteRect = provider.GetSpriteRects().Single();
            var boneProvider = provider.GetDataProvider<ISpriteBoneDataProvider>();
            var meshProvider = provider.GetDataProvider<ISpriteMeshDataProvider>();
            if (boneProvider == null || meshProvider == null)
                throw new InvalidOperationException("Unity 2D Animation Sprite 데이터 공급자를 찾을 수 없습니다.");
            boneProvider.SetBones(spriteRect.spriteID, BuildSpriteBones(part, rig));
            BuildMesh(part, rig, out var vertices, out var indices, out var edges);
            meshProvider.SetVertices(spriteRect.spriteID, vertices);
            meshProvider.SetIndices(spriteRect.spriteID, indices);
            meshProvider.SetEdges(spriteRect.spriteID, edges);
            provider.Apply();
            importer.SaveAndReimport();
        }

        private static List<SpriteBone> BuildSpriteBones(Part part, RigData rig)
        {
            var indices = rig.bones.Select((bone, index) => new { bone.name, index }).ToDictionary(item => item.name, item => item.index);
            var output = new List<SpriteBone>();
            foreach (var bone in rig.bones)
            {
                var parentId = string.IsNullOrEmpty(bone.parent) ? -1 : indices[bone.parent];
                Vector3 position;
                if (parentId < 0)
                    position = new Vector3(bone.x - part.left, part.top + part.height - bone.y, 0f);
                else
                {
                    var parent = rig.bones[parentId];
                    position = new Vector3(bone.x - parent.x, parent.y - bone.y, 0f);
                }
                output.Add(new SpriteBone
                {
                    name = bone.name,
                    guid = GUID.Generate().ToString(),
                    position = position,
                    rotation = Quaternion.identity,
                    length = Mathf.Max(1f, bone.length),
                    parentId = parentId,
                    color = new Color32(151, 226, 255, 255),
                });
            }
            return output;
        }

        private static void BuildMesh(Part part, RigData rig, out Vertex2DMetaData[] vertices, out int[] indices, out Vector2Int[] edges)
        {
            var authored = rig.layerMeshes?.FirstOrDefault(item => item.layerKey == "part:" + part.id);
            if (authored != null && authored.vertices != null && authored.indices != null)
            {
                vertices = authored.vertices.Select(vertex =>
                {
                    if (vertex.boneIndices == null || vertex.weights == null || vertex.boneIndices.Length < 1 || vertex.weights.Length != vertex.boneIndices.Length || vertex.boneIndices.Any(i => i < 0 || i >= rig.bones.Length))
                        throw new InvalidDataException("본 편집 메시 웨이트가 올바르지 않습니다.");
                    return new Vertex2DMetaData
                    {
                        position = new Vector2(vertex.x - part.left, part.top + part.height - vertex.y),
                        boneWeight = new BoneWeight { boneIndex0 = vertex.boneIndices[0], weight0 = vertex.weights[0],
                            boneIndex1 = vertex.boneIndices.Length > 1 ? vertex.boneIndices[1] : vertex.boneIndices[0],
                            weight1 = vertex.weights.Length > 1 ? vertex.weights[1] : 0f }
                    };
                }).ToArray();
                indices = authored.indices;
                var vertexCount = vertices.Length;
                if (indices.Any(i => i < 0 || i >= vertexCount)) throw new InvalidDataException("본 편집 메시 인덱스가 올바르지 않습니다.");
                var authoredEdges = new HashSet<Vector2Int>();
                for (var i = 0; i + 2 < indices.Length; i += 3)
                for (var edge = 0; edge < 3; edge++)
                {
                    var a = indices[i + edge]; var b = indices[i + (edge + 1) % 3];
                    authoredEdges.Add(new Vector2Int(Mathf.Min(a, b), Mathf.Max(a, b)));
                }
                edges = authoredEdges.ToArray();
                return;
            }
            var columns = Mathf.Clamp(rig.mesh != null ? rig.mesh.columns : 5, 2, 12);
            var rows = Mathf.Clamp(rig.mesh != null ? rig.mesh.rows : 5, 2, 12);
            vertices = new Vertex2DMetaData[columns * rows];
            for (var row = 0; row < rows; row++)
            for (var column = 0; column < columns; column++)
            {
                var x = (part.width - 1f) * column / (columns - 1f);
                var y = (part.height - 1f) * row / (rows - 1f);
                var canvasX = part.left + x;
                var canvasY = part.top + part.height - y;
                vertices[row * columns + column] = new Vertex2DMetaData { position = new Vector2(x, y), boneWeight = WeightFor(part, rig, canvasX, canvasY) };
            }
            var triangles = new List<int>();
            var edgeSet = new HashSet<string>();
            var edgeList = new List<Vector2Int>();
            Action<int, int> addEdge = (a, b) =>
            {
                if (a > b) { var swap = a; a = b; b = swap; }
                if (edgeSet.Add(a + ":" + b)) edgeList.Add(new Vector2Int(a, b));
            };
            for (var row = 0; row < rows - 1; row++)
            for (var column = 0; column < columns - 1; column++)
            {
                var a = row * columns + column;
                var b = a + 1;
                var c = a + columns;
                var d = c + 1;
                triangles.AddRange(new[] { a, c, b, b, c, d });
                addEdge(a, b); addEdge(a, c); addEdge(b, c); addEdge(b, d); addEdge(c, d);
            }
            indices = triangles.ToArray();
            edges = edgeList.ToArray();
        }

        // 머리카락 파츠마다 머리 뼈 아래 전용 뼈를 둔다. SpriteSkin 파츠는 렌더러 Transform을 돌려도 모양이 바뀌지 않으므로,
        // 뿌리(정수리 쪽)는 머리 뼈, 끝으로 갈수록 이 뼈를 따르게 가중치를 주고 이 뼈를 흔들어 머리카락 끝을 움직인다.
        private const string HairBonePrefix = "hair_";
        private const float HairRootRatio = 0.2f; // 파츠 높이 중 이 지점(위에서부터)을 머리카락 뿌리로 본다

        // 꼬리도 머리카락처럼 흔든다. 뿌리는 머리 대신 엉덩이 뼈에 붙는다.
        // "tail", "tail_1", "fox tail"은 꼬리, "eyelash_detail"은 아니다 (단어 단위로 본다)
        private static bool IsTail(LayerRecord record) =>
            (record.id ?? string.Empty).ToLowerInvariant().Split('_', ' ', '-').Contains("tail");
        // swing_* (뼈를 직접 적은 꼬리 같은 소품)과 flutter_* (나비)는 머리카락 규칙에서 뺀다
        private static bool IsHair(LayerRecord record)
        {
            var id = (record.id ?? string.Empty).ToLowerInvariant();
            if (id.StartsWith("swing_") || id.StartsWith("flutter_")) return false;
            return id.Contains("hair") || IsTail(record);
        }

        private static void AddHairBones(Manifest manifest, RigData rig)
        {
            if (rig.bones.All(bone => bone.name != "head")) return;
            // 웹 본 편집기가 스킨까지 정한 패키지는 뼈가 이미 완성돼 있다
            if (rig.layerMeshes != null && rig.layerMeshes.Length > 0) return;
            // rig-v2.json에 직접 적은 흔들림 뼈(hair_<id>)는 그대로 두고, 없는 파츠만 자동으로 만든다
            // 뿌리 뼈와, 그 자식인 끝 뼈 두 마디 사슬: 끝 뼈가 뿌리 뼈보다 늦게·더 휘어 흔들린다.
            // rig-v2.json에 뿌리 뼈만 직접 적어 둔 파츠(예: 꼬리)도 끝 뼈는 자동으로 붙인다
            var extra = manifest.parts.Where(IsHair)
                .SelectMany(part =>
                {
                    var rootY = part.top + part.height * HairRootRatio;
                    var midY = rootY + (part.top + part.height - rootY) * HairTipRatio;
                    var x = part.left + part.width * 0.5f;
                    var list = new List<BoneRecord>();
                    if (rig.bones.All(bone => bone.name != HairBonePrefix + part.id))
                        list.Add(new BoneRecord
                        {
                            name = HairBonePrefix + part.id,
                            parent = IsTail(part) && rig.bones.Any(bone => bone.name == "hips") ? "hips" : "head",
                            x = x, y = rootY, length = Mathf.Max(1f, midY - rootY),
                        });
                    if (HairTipIndex(rig, part.id) < 0)
                        list.Add(new BoneRecord
                        {
                            name = HairBonePrefix + part.id + HairTipSuffix,
                            parent = HairBonePrefix + part.id,
                            x = x, y = midY, length = Mathf.Max(1f, part.top + part.height - midY),
                        });
                    return list;
                }).ToArray();
            rig.bones = rig.bones.Concat(extra).ToArray();
        }

        // 끝 뼈 이름은 두 가지다: 이 임포터가 만드는 hair_<id>_tip, 웹 본 편집기가 만드는 hair_tip_<id>
        private static int HairTipIndex(RigData rig, string id) => Array.FindIndex(rig.bones, bone =>
            bone.name == HairBonePrefix + id + HairTipSuffix || bone.name == HairBonePrefix + "tip_" + id);

        private const string HairTipSuffix = "_tip";
        private const float HairTipRatio = 0.5f; // 뿌리에서 끝까지 중 이 지점부터 끝 뼈를 따른다

        private static BoneWeight WeightFor(Part part, RigData rig, float x, float y)
        {
            if (IsHair(part))
            {
                var hairIndex = Array.FindIndex(rig.bones, bone => bone.name == HairBonePrefix + part.id);
                var rootName = hairIndex >= 0 && !string.IsNullOrEmpty(rig.bones[hairIndex].parent) ? rig.bones[hairIndex].parent : "head";
                var headIndex = Array.FindIndex(rig.bones, bone => bone.name == rootName);
                var tipIndex = HairTipIndex(rig, part.id);
                if (hairIndex >= 0 && headIndex >= 0 && tipIndex >= 0)
                {
                    // 머리 → 뿌리 뼈 → 끝 뼈로 이어지게: 앞 절반은 머리↔뿌리, 뒤 절반은 뿌리↔끝
                    var root = part.top + part.height * HairRootRatio;
                    var t = Mathf.Clamp01((y - root) / Mathf.Max(1f, part.top + part.height - root));
                    if (t < HairTipRatio)
                    {
                        var u = t / HairTipRatio; u = u * u * (3f - 2f * u);
                        return u >= 0.5f
                            ? new BoneWeight { boneIndex0 = hairIndex, weight0 = u, boneIndex1 = headIndex, weight1 = 1f - u }
                            : new BoneWeight { boneIndex0 = headIndex, weight0 = 1f - u, boneIndex1 = hairIndex, weight1 = u };
                    }
                    var v = (t - HairTipRatio) / (1f - HairTipRatio); v = v * v * (3f - 2f * v);
                    return v >= 0.5f
                        ? new BoneWeight { boneIndex0 = tipIndex, weight0 = v, boneIndex1 = hairIndex, weight1 = 1f - v }
                        : new BoneWeight { boneIndex0 = hairIndex, weight0 = 1f - v, boneIndex1 = tipIndex, weight1 = v };
                }
                if (hairIndex >= 0 && headIndex >= 0)
                {
                    var root = part.top + part.height * HairRootRatio;
                    var t = Mathf.Clamp01((y - root) / Mathf.Max(1f, part.top + part.height - root));
                    t = t * t * (3f - 2f * t);
                    return t >= 0.5f
                        ? new BoneWeight { boneIndex0 = hairIndex, weight0 = t, boneIndex1 = headIndex, weight1 = 1f - t }
                        : new BoneWeight { boneIndex0 = headIndex, weight0 = 1f - t, boneIndex1 = hairIndex, weight1 = t };
                }
            }

            // 꼬아 올린 다리: 점 거리로 섞으면 정강이가 허벅지·엉덩이 뼈에 반쯤 묶여 덜 흔들린다.
            // 허벅지 선분(thigh_front→shin_swing)과 정강이 선분(shin_swing→foot_front) 중 가까운 쪽을 따르고 무릎 근처만 섞는다
            if (part.id == "leg_front")
            {
                var thigh = Array.FindIndex(rig.bones, bone => bone.name == "thigh_front");
                var shin = Array.FindIndex(rig.bones, bone => bone.name == "shin_swing");
                var foot = Array.FindIndex(rig.bones, bone => bone.name == "foot_front");
                if (thigh >= 0 && shin >= 0 && foot >= 0)
                {
                    var p = new Vector2(x, y);
                    var a = new Vector2(rig.bones[thigh].x, rig.bones[thigh].y);
                    var k = new Vector2(rig.bones[shin].x, rig.bones[shin].y);
                    var f = new Vector2(rig.bones[foot].x, rig.bones[foot].y);
                    var w = Mathf.Clamp01((SegmentDistance(p, a, k) - SegmentDistance(p, k, f)) / 160f + 0.5f);
                    w = w * w * (3f - 2f * w);
                    return w >= 0.5f
                        ? new BoneWeight { boneIndex0 = shin, weight0 = w, boneIndex1 = thigh, weight1 = 1f - w }
                        : new BoneWeight { boneIndex0 = thigh, weight0 = 1f - w, boneIndex1 = shin, weight1 = w };
                }
            }

            // 꼬리 같은 소품(swing_<이름>): 뿌리 뼈 <id>는 붙은 자리, 끝 뼈 <id>_tip은 중간쯤.
            // 뿌리에서 멀어질수록 뿌리 뼈 → 끝 뼈를 따른다 (휘어 있는 꼬리라 높이 대신 뿌리로부터의 거리로 잰다)
            if (part.id.StartsWith("swing_"))
            {
                var root = Array.FindIndex(rig.bones, bone => bone.name == part.id);
                var tip = Array.FindIndex(rig.bones, bone => bone.name == part.id + "_tip");
                if (root >= 0 && tip >= 0)
                {
                    var r = new Vector2(rig.bones[root].x, rig.bones[root].y);
                    var m = new Vector2(rig.bones[tip].x, rig.bones[tip].y);
                    var reach = Vector2.Distance(r, m) + rig.bones[tip].length;
                    var s = Mathf.Clamp01(Vector2.Distance(new Vector2(x, y), r) / Mathf.Max(1f, reach));
                    s = s * s * (3f - 2f * s);
                    return s >= 0.5f
                        ? new BoneWeight { boneIndex0 = tip, weight0 = s, boneIndex1 = root, weight1 = 1f - s }
                        : new BoneWeight { boneIndex0 = root, weight0 = 1f - s, boneIndex1 = tip, weight1 = s };
                }
            }

            var names = InfluenceNames(part, rig);
            var candidates = rig.bones.Select((bone, index) => new { bone, index })
                .Where(item => names.Contains(item.bone.name))
                .Select(item => new { item.index, distance = Mathf.Sqrt(Mathf.Pow(x - item.bone.x, 2f) + Mathf.Pow(y - item.bone.y, 2f)) })
                .OrderBy(item => item.distance).Take(2).ToArray();
            if (candidates.Length == 0) candidates = new[] { new { index = 0, distance = 0f } };
            var first = 1f / Mathf.Max(4f, candidates[0].distance);
            var second = candidates.Length > 1 ? 1f / Mathf.Max(4f, candidates[1].distance) : 0f;
            var total = first + second;
            return new BoneWeight
            {
                boneIndex0 = candidates[0].index,
                weight0 = first / total,
                boneIndex1 = candidates.Length > 1 ? candidates[1].index : candidates[0].index,
                weight1 = second / total,
            };
        }

        private static HashSet<string> InfluenceNames(Part part, RigData rig)
        {
            var id = (part.id ?? string.Empty).ToLowerInvariant();
            bool Has(string bone) => rig.bones.Any(b => b.name == bone);
            // 움직이지 않는 소품(소파, 바닥의 동물, 떠 있는 나비 등): 움직이지 않는 엉덩이 뼈에만 붙인다
            if (id.StartsWith("prop_")) return Names("hips");
            // 떠 있는 나비(flutter_*): 같은 이름의 뼈 하나에 통째로 붙어 떠돌고 날갯짓한다
            if (id.StartsWith("flutter_") && Has(id)) return Names(id);
            // 따로 움직이는 동물 귀 (ear_l / ear_r 뼈가 있을 때): 귀 뿌리를 축으로 통째로 돈다
            if ((id == "ear_l" || id == "ear_r") && Has(id)) return Names(id);
            // 가슴: 위쪽 가장자리는 chest, 아래로 갈수록 출렁이는 bust 뼈를 따른다
            if (id.Contains("bust") && Has("bust")) return Names("bust", "chest");
            // 꼬아 올린 다리 (foot_front가 없을 때의 대체): 허벅지는 고정, 정강이는 shin_swing 뼈를 따라 흔들린다
            if (id == "leg_front" && Has("shin_swing")) return Names("hips", "thigh_front", "shin_swing");
            if (id.Contains("eye") || id.Contains("iride") || id.Contains("lash") || id.Contains("brow") || id.Contains("nose") || id.Contains("mouth") || id == "face" || id == "head" || id.StartsWith("ears"))
                return Names("head");
            if (id.Contains("hair") || id.Contains("headwear") || id == "ears")
                return Names("head", "neck", "chest");
            if (id.Contains("neck")) return Names("neck", "chest");
            // 긴 코트(coat, coat_back): 몸통을 따르고, 아랫단은 엉덩이 뼈를 따라 체중 이동에 살짝 흔들린다 (머리·손은 따르지 않음)
            if (id.StartsWith("coat")) return Names("hips", "spine", "chest", "neck", "shoulder_l", "shoulder_r");
            if (id.Contains("hand") || id.Contains("arm"))
            {
                var side = part.left + part.width * 0.5f < rig.bones[0].x ? "l" : "r";
                return Names("shoulder_" + side, "arm_" + side, "hand_" + side, "chest");
            }
            if (id.Contains("leg") || id.Contains("foot") || id.Contains("shoe"))
                return Names("hips", "leg_l", "knee_l", "foot_l", "leg_r", "knee_r", "foot_r");
            if (id.Contains("bottom") || id.Contains("skirt")) return Names("hips", "leg_l", "leg_r", "spine", "skirt_c", "skirt_l", "skirt_r");
            if (id.Contains("top") || id.Contains("object"))
                return Names("hips", "spine", "chest", "neck", "shoulder_l", "shoulder_r", "hand_l", "hand_r");
            return Names("hips", "spine", "chest", "neck", "head", "leg_l", "leg_r");
        }

        private static HashSet<string> Names(params string[] values) => new HashSet<string>(values);

        private static float SegmentDistance(Vector2 p, Vector2 a, Vector2 b)
        {
            var ab = b - a;
            var t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(0.0001f, ab.sqrMagnitude));
            return Vector2.Distance(p, a + ab * t);
        }

        private static string BuildPrefab(string assetRoot, Manifest manifest, RigData rig)
        {
            var root = new GameObject("RiggingV2Avatar");
            var boneRoot = new GameObject("Skeleton").transform;
            boneRoot.SetParent(root.transform, false);
            var bones = CreateBoneHierarchy(boneRoot, manifest.canvas, rig);
            var controller = root.AddComponent<RiggingV1Avatar>();
            var v2Controller = root.AddComponent<RiggingV2Avatar>();
            var eyesOpen = new List<SpriteRenderer>();
            var eyesClosed = new List<SpriteRenderer>();
            var eyesSmile = new List<SpriteRenderer>();
            var hair = new List<Transform>();
            var equipment = new List<Transform>();
            var cloth = new List<Transform>();
            SpriteRenderer mouthOpen = null, mouthClosed = null;
            var layerOrder = (manifest.layerOrder ?? Array.Empty<string>())
                .Select((key, index) => new { key, index }).ToDictionary(item => item.key, item => item.index);

            for (var i = 0; i < manifest.parts.Length; i++)
            {
                var part = manifest.parts[i];
                var order = layerOrder.TryGetValue("part:" + part.id, out var savedOrder) ? savedOrder : i;
                var renderer = CreateLayer(root.transform, assetRoot, part, order, manifest.canvas);
                BindSkin(renderer.gameObject, bones);
                if (part.id.StartsWith("eyewhite") || part.id.StartsWith("irides") || part.id.StartsWith("eyelash")) eyesOpen.Add(renderer);
                if (part.id == "mouth_open") mouthOpen = renderer;
                if (IsHair(part))
                {
                    // 흔들림은 SpriteSkin이 따르는 머리카락 뼈에 건다 (없으면 예전처럼 렌더러)
                    var hairBone = FindBoneOrNull(rig, bones, HairBonePrefix + part.id);
                    hair.Add(hairBone ? hairBone : renderer.transform);
                    var tipIndex = HairTipIndex(rig, part.id);
                    if (tipIndex >= 0) hair.Add(bones[tipIndex]);
                }
                if (part.id.Contains("object")) equipment.Add(renderer.transform);
                if (part.id.Contains("bottom") || part.id.Contains("skirt")) cloth.Add(renderer.transform);
            }
            var head = bones[Array.FindIndex(rig.bones, bone => bone.name == "head")];
            var expressions = manifest.expressions ?? Array.Empty<Expression>();
            for (var i = 0; i < expressions.Length; i++)
            {
                var expression = expressions[i];
                if (!string.IsNullOrEmpty(expression.variantOf)) continue;
                var order = layerOrder.TryGetValue("expression:" + expression.id, out var savedOrder) ? savedOrder : 1000 + i;
                var renderer = CreateLayer(root.transform, assetRoot, expression, order, manifest.canvas);
                renderer.transform.SetParent(head, true);
                if (expression.id == "eye_open_original") eyesOpen.Add(renderer);
                if (expression.id.StartsWith("eye_close")) eyesClosed.Add(renderer);
                if (expression.id.StartsWith("eye_smile")) eyesSmile.Add(renderer);
                if (expression.id == "mouth_open") mouthOpen = renderer;
                if (expression.id == "mouth_close") mouthClosed = renderer;
            }
            controller.Configure(eyesOpen.ToArray(), eyesClosed.ToArray(), mouthOpen, mouthClosed, hair.ToArray(), equipment.ToArray(), cloth.ToArray(), eyesSmile: eyesSmile.ToArray());
            v2Controller.Configure(FindBone(rig, bones, "hips"), FindBone(rig, bones, "spine"), FindBone(rig, bones, "chest"), FindBone(rig, bones, "neck"), head,
                FindBoneOrNull(rig, bones, "skirt_c"), FindBoneOrNull(rig, bones, "skirt_l"), FindBoneOrNull(rig, bones, "skirt_r"),
                FindBoneOrNull(rig, bones, "leg_l"), FindBoneOrNull(rig, bones, "leg_r"));
            RiggingV2AnimationBuilder.Build(assetRoot, root, bones, rig.animations, PixelsPerUnit, new MonoBehaviour[] { controller, v2Controller });
            var prefabPath = assetRoot + "/RiggingV2Avatar.prefab";
            var avatarPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);
            BuildPortraitPrefab(assetRoot, avatarPrefab, manifest.canvas);
            AssetDatabase.SaveAssets();
            return prefabPath;
        }

        private static void BuildPortraitPrefab(string assetRoot, GameObject avatarPrefab, CanvasInfo canvas)
        {
            var root = new GameObject("RiggingV2Portrait", typeof(RectTransform), typeof(CanvasRenderer), typeof(RawImage), typeof(RiggingV2Portrait));
            var rect = root.GetComponent<RectTransform>();
            var height = 500f;
            var width = height * canvas.width / Mathf.Max(1f, canvas.height);
            if (width > 700f)
            {
                height *= 700f / width;
                width = 700f;
            }
            rect.sizeDelta = new Vector2(Mathf.Max(100f, width), Mathf.Max(100f, height));
            var image = root.GetComponent<RawImage>();
            image.color = Color.white;
            image.raycastTarget = false;
            root.GetComponent<RiggingV2Portrait>().Configure(avatarPrefab);
            var portraitPath = assetRoot + "/RiggingV2Portrait.prefab";
            PrefabUtility.SaveAsPrefabAsset(root, portraitPath);
            UnityEngine.Object.DestroyImmediate(root);
            Debug.Log("Rigging V2 UI portrait prefab 생성: " + portraitPath);
        }

        private static Transform[] CreateBoneHierarchy(Transform parent, CanvasInfo canvas, RigData rig)
        {
            var output = new Transform[rig.bones.Length];
            var indexByName = rig.bones.Select((bone, index) => new { bone.name, index }).ToDictionary(item => item.name, item => item.index);
            for (var i = 0; i < rig.bones.Length; i++)
            {
                var record = rig.bones[i];
                var bone = new GameObject(record.name).transform;
                var parentIndex = string.IsNullOrEmpty(record.parent) ? -1 : indexByName[record.parent];
                bone.SetParent(parentIndex < 0 ? parent : output[parentIndex], false);
                if (parentIndex < 0)
                    bone.localPosition = CanvasToWorld(record.x, record.y, canvas);
                else
                {
                    var owner = rig.bones[parentIndex];
                    bone.localPosition = new Vector3((record.x - owner.x) / PixelsPerUnit, (owner.y - record.y) / PixelsPerUnit, 0f);
                }
                output[i] = bone;
            }
            return output;
        }

        private static Vector3 CanvasToWorld(float x, float y, CanvasInfo canvas) =>
            new Vector3((x - canvas.width * 0.5f) / PixelsPerUnit, (canvas.height * 0.5f - y) / PixelsPerUnit, 0f);

        private static SpriteRenderer CreateLayer(Transform parent, string assetRoot, LayerRecord record, int order, CanvasInfo canvas)
        {
            var sprite = AssetDatabase.LoadAssetAtPath<Sprite>(assetRoot + "/" + record.file);
            if (!sprite) throw new InvalidDataException("Sprite가 없습니다: " + record.file);
            var child = new GameObject(record.id);
            child.transform.SetParent(parent, false);
            child.transform.localPosition = new Vector3(
                (record.left + record.width * 0.5f - canvas.width * 0.5f) / PixelsPerUnit,
                (canvas.height * 0.5f - record.top - record.height * 0.5f) / PixelsPerUnit, 0f);
            var renderer = child.AddComponent<SpriteRenderer>();
            renderer.sprite = sprite;
            renderer.sortingOrder = order;
            return renderer;
        }

        private static void BindSkin(GameObject target, Transform[] bones)
        {
            var skin = target.AddComponent<SpriteSkin>();
            var serialized = new SerializedObject(skin);
            serialized.FindProperty("m_RootBone").objectReferenceValue = bones[0];
            var boneArray = serialized.FindProperty("m_BoneTransforms");
            boneArray.arraySize = bones.Length;
            for (var i = 0; i < bones.Length; i++) boneArray.GetArrayElementAtIndex(i).objectReferenceValue = bones[i];
            serialized.ApplyModifiedPropertiesWithoutUndo();
            skin.alwaysUpdate = true;
        }

        private static Transform FindBone(RigData rig, Transform[] bones, string name) => bones[Array.FindIndex(rig.bones, bone => bone.name == name)];
        private static Transform FindBoneOrNull(RigData rig, Transform[] bones, string name)
        {
            var index = Array.FindIndex(rig.bones, bone => bone.name == name);
            return index >= 0 ? bones[index] : null;
        }
        private static string Sanitize(string name)
        {
            var invalid = Path.GetInvalidFileNameChars();
            return new string(name.Select(character => invalid.Contains(character) ? '_' : character).ToArray());
        }
    }
}
