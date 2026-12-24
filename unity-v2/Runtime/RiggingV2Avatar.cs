using UnityEngine;

namespace SpriteLab.RiggingV2
{
    public sealed class RiggingV2Avatar : MonoBehaviour
    {
        [Header("Automatic idle preview")]
        [SerializeField] private bool automaticIdle = true;
        [SerializeField, Range(0f, 3f)] private float bodySwayDegrees = 0.65f;
        [SerializeField, Range(0f, 3f)] private float headFollowDegrees = 0.45f;
        [SerializeField, Range(0f, 0.03f)] private float breathingScale = 0.008f;
        [SerializeField, Range(0.1f, 3f)] private float idleSpeed = 0.8f;
        [Tooltip("상체(spine 아래)가 위아래로 오르내리는 폭 (월드 단위, 100px = 1)")]
        [SerializeField, Range(0f, 0.2f)] private float bodyBob;

        [SerializeField] private Transform hips;
        [SerializeField] private Transform spine;
        [SerializeField] private Transform chest;
        [SerializeField] private Transform neck;
        [SerializeField] private Transform head;
        [SerializeField] private Transform skirtCenter;
        [SerializeField] private Transform skirtLeft;
        [SerializeField] private Transform skirtRight;
        [SerializeField] private Transform legLeft;
        [SerializeField] private Transform legRight;

        [Header("Arms (비워 두면 이름으로 자동 연결: shoulder_l/r, arm_l/r, hand_l/r)")]
        [Tooltip("팔이 숨쉬기·몸통에 맞춰 흔들리는 폭. 0이면 팔은 가만히 있다")]
        [SerializeField, Range(0f, 6f)] private float armSwayDegrees;
        [SerializeField] private Transform shoulderLeft;
        [SerializeField] private Transform shoulderRight;
        [SerializeField] private Transform armLeft;
        [SerializeField] private Transform armRight;
        [SerializeField] private Transform handLeft;
        [SerializeField] private Transform handRight;

        private Quaternion spineRest;
        private Vector3 spinePosition;
        private Quaternion chestRest;
        private Quaternion neckRest;
        private Quaternion headRest;
        private Vector3 chestScale;
        private Quaternion skirtCenterRest;
        private Quaternion skirtLeftRest;
        private Quaternion skirtRightRest;
        private Quaternion legLeftRest;
        private Quaternion legRightRest;
        private Quaternion shoulderLeftRest, shoulderRightRest, armLeftRest, armRightRest, handLeftRest, handRightRest;

        // 아래 뼈들은 리그에 그 이름의 뼈가 있을 때만 움직인다 (없으면 아무 일도 안 함)
        [Header("Extras (뼈 이름으로 자동 연결: ear_l/r, bust, shin_swing)")]
        [Tooltip("동물 귀가 가끔 바깥으로 파닥 접혔다 돌아오는 각도(도)")]
        [SerializeField, Range(0f, 25f)] private float earTwitchDegrees = 12f;
        [SerializeField] private Vector2 earTwitchInterval = new Vector2(2.5f, 6f);
        [Tooltip("가슴이 숨쉬기를 조금 늦게 따라 출렁이는 폭 (월드 단위)")]
        [SerializeField, Range(0f, 0.2f)] private float bustBounce = 0.05f;
        [Tooltip("다리를 꼬고 앉았을 때 위에 올린 정강이가 천천히 흔들리는 각도(도)")]
        [SerializeField, Range(0f, 8f)] private float shinSwingDegrees = 2.5f;
        [Tooltip("서 있을 때 골반이 좌우로 기우는 체중 이동 각도(도). 다리 뼈(leg_l/r)가 있을 때만")]
        [SerializeField, Range(0f, 4f)] private float hipShiftDegrees = 2f;
        [Tooltip("서 있을 때 골반이 좌우로 옮겨 가는 체중 이동 폭 (리그 단위, 100px = 1). 발은 제자리에 남고 상체는 절반만 따라간다")]
        [SerializeField, Range(0f, 0.3f)] private float hipSlide = 0.08f;
        [Tooltip("두 다리를 서로 반대로 흔드는 각도(도). 발이 미끄러져 보이므로 기본 0")]
        [SerializeField, Range(0f, 3f)] private float legStepDegrees;
        [Header("Props (뼈 이름으로 자동 연결: swing_* + swing_*_tip, flutter_*)")]
        [Tooltip("동물 꼬리 같은 소품(swing_*)이 천천히 살랑이는 각도(도). 끝 마디는 더 늦게·더 크게 휜다")]
        [SerializeField, Range(0f, 20f)] private float propSwingDegrees = 5f;
        [SerializeField, Range(0.1f, 3f)] private float propSwingSpeed = 1.1f;
        [Tooltip("떠 있는 나비(flutter_*)가 제자리 주변을 떠도는 반경 (월드 단위)")]
        [SerializeField, Range(0f, 0.5f)] private float flutterDrift = 0.14f;
        [Tooltip("날갯짓 때 나비가 가로로 접히는 정도 (0~1)")]
        [SerializeField, Range(0f, 0.9f)] private float flutterFlapDepth = 0.5f;
        [SerializeField, Range(0.5f, 8f)] private float flutterFlapHz = 2.2f;
        private Transform[] swingRoots = new Transform[0], swingTips = new Transform[0], flutters = new Transform[0];
        private Quaternion[] swingRootRests = new Quaternion[0], swingTipRests = new Quaternion[0];
        private Vector3[] flutterRests = new Vector3[0];

        [Header("Gestures (PlayGesture: nod 끄덕 / tilt 갸웃 / laugh 들썩 / wave 손 흔들기)")]
        [Tooltip("몸짓 크기 배율. 캔버스가 작거나 큰 캐릭터는 여기서 맞춘다")]
        [SerializeField, Range(0f, 3f)] private float gestureScale = 1f;
        [Tooltip("손 흔들기(wave) 때 팔꿈치가 좌우로 도는 각도(도). 손이 더 높이 있는 팔로 흔든다")]
        [SerializeField, Range(0f, 40f)] private float waveDegrees = 14f;
        [SerializeField, Range(0.3f, 4f)] private float waveHz = 1.6f;
        [SerializeField, Range(0.5f, 6f)] private float waveDuration = 2.6f;
        private string gesture;
        private float gestureStart = -10f, gestureSide = 1f;
        private float waveWeight, wavePhase;
        private bool armsMoved;
        private int waveSide = -1; // -1 왼쪽 뼈(_l), 1 오른쪽 뼈(_r)
        private Vector3 headRestPosition, headRestScale = Vector3.one, chestRestPosition, gestureChestOffset;

        /// <summary>짧은 몸짓을 한 번 재생한다. idle 움직임 위에 얹힌다. 모르는 이름은 무시.</summary>
        public void PlayGesture(string id)
        {
            gesture = id;
            gestureStart = Time.time;
            gestureSide = Random.value < 0.5f ? -1f : 1f;
            if (id == "laugh") nextEarTwitch = Time.time + 0.15f; // 웃으며 들썩일 때 귀도 같이 파닥
            if (id == "wave")
            {
                // 손이 더 높이 올라가 있는 팔로 흔든다 (한쪽 팔만 있으면 그 팔)
                if (armLeft && armRight && handLeft && handRight) waveSide = handLeft.position.y >= handRight.position.y ? -1 : 1;
                else waveSide = armLeft ? -1 : 1;
            }
        }

        /// <summary>손 흔들기를 할 수 있는 팔 뼈(arm_l/arm_r)가 있는지</summary>
        public bool CanWave => armLeft || armRight;

        private void ApplyGesture()
        {
            // 위치·크기는 idle이 덮어쓰지 않으므로 매 프레임 쉬는 자세로 되돌린 뒤 얹는다
            if (head) { head.localPosition = headRestPosition; head.localScale = headRestScale; }
            if (chest) chest.localPosition = chestRestPosition;
            gestureChestOffset = Vector3.zero;
            waveWeight = 0f;
            if (string.IsNullOrEmpty(gesture)) return;
            var t = Time.time - gestureStart;
            var k = gestureScale;
            switch (gesture)
            {
                case "wave":
                {
                    // 0.3초에 걸쳐 팔을 흔들기 시작해 마지막 0.45초 동안 잦아든다. 실제 회전은 Update 끝의 팔 블록에서 얹는다
                    if (t > waveDuration) { gesture = null; return; }
                    waveWeight = Mathf.SmoothStep(0f, 1f, t / 0.3f) * (1f - Mathf.SmoothStep(0f, 1f, (t - (waveDuration - 0.45f)) / 0.45f)) * k;
                    wavePhase = t * waveHz * Mathf.PI * 2f;
                    break;
                }
                case "nod":
                {
                    // 두 번 끄덕: 첫 번째는 깊게, 두 번째는 얕게. 정면 그림이라 머리가 내려가며 세로로 살짝 눌린다
                    if (t > 0.9f) { gesture = null; return; }
                    var dip = t < 0.45f ? Mathf.Sin(Mathf.PI * t / 0.45f) : 0.55f * Mathf.Sin(Mathf.PI * Mathf.Clamp01((t - 0.45f) / 0.4f));
                    dip = Mathf.Max(0f, dip) * k;
                    if (head)
                    {
                        head.localPosition = headRestPosition + new Vector3(0f, -0.12f * dip, 0f);
                        head.localScale = new Vector3(headRestScale.x, headRestScale.y * (1f - 0.03f * dip), headRestScale.z);
                        head.localRotation *= Quaternion.Euler(0f, 0f, 1.2f * dip * gestureSide);
                    }
                    if (chest) { gestureChestOffset = new Vector3(0f, -0.025f * dip, 0f); chest.localPosition = chestRestPosition + gestureChestOffset; }
                    break;
                }
                case "tilt":
                {
                    // 갸웃: 고개를 한쪽으로 기울여 잠깐 멈췄다가 돌아온다. 목도 조금 따라간다
                    if (t > 1.8f) { gesture = null; return; }
                    var w = Mathf.SmoothStep(0f, 1f, t / 0.3f) * (1f - Mathf.SmoothStep(0f, 1f, (t - 1.3f) / 0.5f)) * k;
                    if (head) head.localRotation *= Quaternion.Euler(0f, 0f, 9f * w * gestureSide);
                    if (neck) neck.localRotation *= Quaternion.Euler(0f, 0f, 2.5f * w * gestureSide);
                    break;
                }
                case "laugh":
                {
                    // 어깨 들썩: 상체가 짧게 세 번 튀어 오르며 잦아든다. 머리는 살짝 젖혀진다
                    if (t > 1.0f) { gesture = null; return; }
                    var env = 1f - t;
                    var b = Mathf.Abs(Mathf.Sin(t * Mathf.PI * 3.5f)) * env * env * k;
                    if (chest) { gestureChestOffset = new Vector3(0f, 0.11f * b, 0f); chest.localPosition = chestRestPosition + gestureChestOffset; }
                    if (head)
                    {
                        head.localPosition = headRestPosition + new Vector3(0f, 0.035f * b, 0f);
                        head.localRotation *= Quaternion.Euler(0f, 0f, 1.5f * b * gestureSide);
                    }
                    break;
                }
                default:
                    gesture = null;
                    break;
            }
        }

        private Quaternion hipsRest;
        // 체중 이동용. 위치는 모두 골반의 부모 공간에서 쉬는 자세로 잰 값
        private Transform footLeft, footRight;
        private Quaternion footLeftRest, footRightRest;
        private Vector3 legLeftScale = Vector3.one, legRightScale = Vector3.one;
        private Vector3 hipsRestPosition;
        private Vector2 hipsRestPoint, legLeftPoint, legRightPoint, legLeftEnd, legRightEnd;
        private bool legLeftPlanted, legRightPlanted;
        private float leanHeight;
        private Transform earLeft, earRight, bust, shinSwing;
        private Quaternion earLeftRest, earRightRest, shinSwingRest;
        private Vector3 bustRest, bustVelocity, bustOffset;
        private float nextEarTwitch, earTwitchStart = -10f;
        private int earTwitchSide; // 0 둘 다, 1 왼쪽, 2 오른쪽

        public void Configure(Transform hipsBone, Transform spineBone, Transform chestBone, Transform neckBone, Transform headBone,
            Transform skirtCenterBone = null, Transform skirtLeftBone = null, Transform skirtRightBone = null,
            Transform legLeftBone = null, Transform legRightBone = null)
        {
            hips = hipsBone;
            spine = spineBone;
            chest = chestBone;
            neck = neckBone;
            head = headBone;
            skirtCenter = skirtCenterBone;
            skirtLeft = skirtLeftBone;
            skirtRight = skirtRightBone;
            legLeft = legLeftBone;
            legRight = legRightBone;
            CachePose();
        }

        public void ApplyIdleSettings(bool enabled, float bodySway, float headFollow, float breathing, float speed, float bob = 0f, float armSway = 0f)
        {
            armSwayDegrees = Mathf.Max(0f, armSway);
            bodyBob = Mathf.Max(0f, bob);
            automaticIdle = enabled;
            bodySwayDegrees = Mathf.Max(0f, bodySway);
            headFollowDegrees = Mathf.Max(0f, headFollow);
            breathingScale = Mathf.Max(0f, breathing);
            idleSpeed = Mathf.Max(0.01f, speed);
        }

        private void Awake()
        {
            FindArmBones();
            CachePose();
        }

        // 임포터가 팔 뼈를 연결하지 않으므로 이름으로 찾는다 (이미 연결돼 있으면 그대로)
        private void FindArmBones()
        {
            // 파츠 렌더러가 뼈와 같은 이름(ear_l 등)일 수 있어서 뼈 루트(Skeleton) 아래에서 먼저 찾는다
            var skeleton = transform.Find("Skeleton");
            Transform Find(string boneName)
            {
                foreach (var t in (skeleton ? skeleton : transform).GetComponentsInChildren<Transform>(true))
                    if (t.name == boneName) return t;
                return null;
            }
            if (!shoulderLeft) shoulderLeft = Find("shoulder_l");
            if (!shoulderRight) shoulderRight = Find("shoulder_r");
            if (!armLeft) armLeft = Find("arm_l");
            if (!armRight) armRight = Find("arm_r");
            if (!handLeft) handLeft = Find("hand_l");
            if (!handRight) handRight = Find("hand_r");
            earLeft = Find("ear_l");
            earRight = Find("ear_r");
            bust = Find("bust");
            shinSwing = Find("shin_swing");
            footLeft = Find("foot_l");
            footRight = Find("foot_r");

            var roots = new System.Collections.Generic.List<Transform>();
            var tips = new System.Collections.Generic.List<Transform>();
            var flutterList = new System.Collections.Generic.List<Transform>();
            if (skeleton)
                foreach (var t in skeleton.GetComponentsInChildren<Transform>(true))
                {
                    if (t.name.StartsWith("swing_") && !t.name.EndsWith("_tip")) { roots.Add(t); tips.Add(Find(t.name + "_tip")); }
                    else if (t.name.StartsWith("flutter_")) flutterList.Add(t);
                }
            swingRoots = roots.ToArray();
            swingTips = tips.ToArray();
            flutters = flutterList.ToArray();
        }

        // 꼬리 같은 소품: 뿌리 마디가 천천히 흔들리고 끝 마디가 늦게 따라 휜다
        private void UpdateSwings()
        {
            var t = Time.time * propSwingSpeed;
            for (var i = 0; i < swingRoots.Length; i++)
            {
                var offset = i * 1.9f;
                if (swingRoots[i]) swingRoots[i].localRotation = swingRootRests[i] * Quaternion.Euler(0f, 0f, Mathf.Sin(t + offset) * propSwingDegrees);
                if (swingTips[i]) swingTips[i].localRotation = swingTipRests[i] * Quaternion.Euler(0f, 0f, Mathf.Sin(t + offset - 0.9f) * propSwingDegrees * 1.4f);
            }
        }

        // 나비: 제자리 주변을 천천히 떠돌고, 가끔 몇 번씩 날갯짓한다 (가로로 접혔다 펴짐)
        private void UpdateFlutters()
        {
            var t = Time.time;
            for (var i = 0; i < flutters.Length; i++)
            {
                var f = flutters[i];
                if (!f) continue;
                var seed = i * 2.37f;
                var drift = new Vector3(Mathf.Sin(t * 0.53f + seed) + 0.4f * Mathf.Sin(t * 1.31f + seed * 1.7f),
                    Mathf.Sin(t * 0.71f + seed * 1.3f) + 0.3f * Mathf.Sin(t * 1.67f + seed), 0f) * (flutterDrift * 0.7f);
                var parentScale = f.parent ? f.parent.lossyScale.x : 1f;
                f.localPosition = flutterRests[i] + drift / Mathf.Max(0.0001f, parentScale);
                // 날갯짓 구간: 느린 사인이 문턱을 넘을 때만 빠르게 펄럭인다
                var burst = Mathf.Clamp01((Mathf.Sin(t * 0.47f + seed * 1.9f) + 0.15f) * 1.6f);
                var beat = (1f - Mathf.Cos(t * Mathf.PI * 2f * flutterFlapHz + seed)) * 0.5f;
                f.localScale = new Vector3(1f - flutterFlapDepth * burst * beat, 1f, 1f);
                f.localRotation = Quaternion.Euler(0f, 0f, Mathf.Sin(t * 0.9f + seed) * 6f);
            }
        }

        // 귀: 가끔 한쪽(또는 양쪽)이 빠르게 바깥으로 접혔다가 살짝 튕기며 돌아온다
        private void UpdateEars()
        {
            if (!earLeft && !earRight) return;
            var now = Time.time;
            if (now >= nextEarTwitch)
            {
                earTwitchStart = now;
                earTwitchSide = Random.Range(0, 3);
                nextEarTwitch = now + Random.Range(earTwitchInterval.x, Mathf.Max(earTwitchInterval.x, earTwitchInterval.y));
            }
            var t = now - earTwitchStart;
            // 0.07초에 최대로 젖혔다가 0.35초 동안 감쇠 진동하며 돌아온다
            var flick = t < 0.07f ? t / 0.07f : Mathf.Exp(-(t - 0.07f) * 9f) * Mathf.Cos((t - 0.07f) * 22f);
            if (t > 0.6f) flick = 0f;
            var angle = flick * earTwitchDegrees;
            if (earLeft) earLeft.localRotation = earLeftRest * Quaternion.Euler(0f, 0f, earTwitchSide != 2 ? angle : 0f);
            if (earRight) earRight.localRotation = earRightRest * Quaternion.Euler(0f, 0f, earTwitchSide != 1 ? -angle : 0f);
        }

        // 가슴: 숨쉬기를 조금 늦게 따라 오르내리고, 스프링이라 끝에서 살짝 출렁인다
        private void UpdateBust(float phase)
        {
            if (!bust || bustBounce <= 0f) return;
            var dt = Mathf.Min(Time.deltaTime, 0.05f);
            var lagged = (Mathf.Sin(phase * 1.7f - 1.5f) + 1f) * 0.5f;
            // 몸짓으로 가슴뼈가 들썩이면 가슴은 한 박자 늦게 따라온다 (반대 방향으로 끌려 있다가 튕김)
            var target = new Vector3(0f, (lagged - 0.5f) * 2f * bustBounce, 0f) - gestureChestOffset * 0.8f;
            const float stiffness = 90f, damping = 7f;
            bustVelocity += (target - bustOffset) * stiffness * dt;
            bustVelocity *= Mathf.Exp(-damping * dt);
            bustOffset += bustVelocity * dt;
            var parentScale = bust.parent ? bust.parent.lossyScale.y : 1f;
            bust.localPosition = bustRest + bustOffset / Mathf.Max(0.0001f, parentScale);
        }

        private void CachePose()
        {
            shoulderLeftRest = shoulderLeft ? shoulderLeft.localRotation : Quaternion.identity;
            shoulderRightRest = shoulderRight ? shoulderRight.localRotation : Quaternion.identity;
            armLeftRest = armLeft ? armLeft.localRotation : Quaternion.identity;
            armRightRest = armRight ? armRight.localRotation : Quaternion.identity;
            handLeftRest = handLeft ? handLeft.localRotation : Quaternion.identity;
            handRightRest = handRight ? handRight.localRotation : Quaternion.identity;
            spineRest = spine ? spine.localRotation : Quaternion.identity;
            spinePosition = spine ? spine.localPosition : Vector3.zero;
            chestRest = chest ? chest.localRotation : Quaternion.identity;
            neckRest = neck ? neck.localRotation : Quaternion.identity;
            headRest = head ? head.localRotation : Quaternion.identity;
            headRestPosition = head ? head.localPosition : Vector3.zero;
            headRestScale = head ? head.localScale : Vector3.one;
            chestRestPosition = chest ? chest.localPosition : Vector3.zero;
            chestScale = chest ? chest.localScale : Vector3.one;
            skirtCenterRest = skirtCenter ? skirtCenter.localRotation : Quaternion.identity;
            skirtLeftRest = skirtLeft ? skirtLeft.localRotation : Quaternion.identity;
            skirtRightRest = skirtRight ? skirtRight.localRotation : Quaternion.identity;
            legLeftRest = legLeft ? legLeft.localRotation : Quaternion.identity;
            legRightRest = legRight ? legRight.localRotation : Quaternion.identity;
            hipsRest = hips ? hips.localRotation : Quaternion.identity;
            hipsRestPosition = hips ? hips.localPosition : Vector3.zero;
            legLeftScale = legLeft ? legLeft.localScale : Vector3.one;
            legRightScale = legRight ? legRight.localScale : Vector3.one;
            footLeftRest = footLeft ? footLeft.localRotation : Quaternion.identity;
            footRightRest = footRight ? footRight.localRotation : Quaternion.identity;
            CacheWeightShift();
            earLeftRest = earLeft ? earLeft.localRotation : Quaternion.identity;
            earRightRest = earRight ? earRight.localRotation : Quaternion.identity;
            shinSwingRest = shinSwing ? shinSwing.localRotation : Quaternion.identity;
            bustRest = bust ? bust.localPosition : Vector3.zero;
            nextEarTwitch = Time.time + Random.Range(1f, 3f);
            swingRootRests = System.Array.ConvertAll(swingRoots, t => t ? t.localRotation : Quaternion.identity);
            swingTipRests = System.Array.ConvertAll(swingTips, t => t ? t.localRotation : Quaternion.identity);
            flutterRests = System.Array.ConvertAll(flutters, t => t ? t.localPosition : Vector3.zero);
        }

        // 체중 이동 계산에 쓰는 쉬는 자세의 관절 위치. 발 뼈가 없으면 무릎을 다리 끝으로 본다
        private void CacheWeightShift()
        {
            legLeftPlanted = legRightPlanted = false;
            leanHeight = 0f;
            if (!hips) return;
            Vector2 Point(Transform bone) => hips.parent ? (Vector2)hips.parent.InverseTransformPoint(bone.position) : (Vector2)bone.position;
            Transform End(Transform foot, Transform leg, string knee)
            {
                if (foot) return foot;
                foreach (var t in leg.GetComponentsInChildren<Transform>(true))
                    if (t.name == knee) return t;
                return null;
            }
            hipsRestPoint = Point(hips);
            if (legLeft && End(footLeft, legLeft, "knee_l") is Transform leftEnd)
            {
                legLeftPoint = Point(legLeft); legLeftEnd = Point(leftEnd); legLeftPlanted = true;
            }
            if (legRight && End(footRight, legRight, "knee_r") is Transform rightEnd)
            {
                legRightPoint = Point(legRight); legRightEnd = Point(rightEnd); legRightPlanted = true;
            }
            if (spine && head) leanHeight = Mathf.Max(0.01f, Point(head).y - Point(spine).y);
        }

        // 골반 관절이 옮겨 간 뒤에도 다리 끝(발)이 쉬던 자리에 남으려면 다리가 돌아야 하는 각도(도)와 늘어나야 하는 비율.
        // 돌리기만 하면 길이가 조금 안 맞아 발이 뜨거나 가라앉으므로, 다리를 1% 안팎으로 늘이고 줄여 정확히 맞춘다
        private float PlantAngle(bool planted, Vector2 legPoint, Vector2 endPoint, float slide, float hipShift, out float stretch)
        {
            stretch = 1f;
            if (!planted) return 0f;
            var joint = hipsRestPoint + new Vector2(slide, 0f) + (Vector2)(Quaternion.Euler(0f, 0f, hipShift) * (legPoint - hipsRestPoint));
            var rest = endPoint - legPoint;
            var now = endPoint - joint;
            if (rest.sqrMagnitude > 0.000001f) stretch = now.magnitude / rest.magnitude;
            return Vector2.SignedAngle(rest, now);
        }

        private void Update()
        {
            if (!automaticIdle) return;
            var phase = Time.time * idleSpeed;
            var sway = Mathf.Sin(phase) * bodySwayDegrees;
            var breath = (Mathf.Sin(phase * 1.7f - 0.8f) + 1f) * 0.5f;
            // 서 있는 캐릭터의 체중 이동: 골반이 천천히 한쪽으로 옮겨 가며 기울고(실리는 쪽 골반이 올라감),
            // 다리는 발이 제자리에 남도록 돌고, 상체는 이동의 절반을 되돌린다(허리가 안쪽으로 기울고 가슴이 다시 선다)
            var standing = hips && legLeft && legRight;
            var weight = standing ? Mathf.Sin(phase * 0.45f + 0.9f) : 0f;
            var hipShift = weight * hipShiftDegrees;
            var slide = weight * hipSlide;
            if (standing)
            {
                hips.localRotation = hipsRest * Quaternion.Euler(0f, 0f, hipShift);
                hips.localPosition = hipsRestPosition + new Vector3(slide, 0f, 0f);
            }
            var lean = standing && leanHeight > 0f ? Mathf.Atan2(slide * 0.5f, leanHeight) * Mathf.Rad2Deg : 0f;
            if (spine)
            {
                spine.localRotation = spineRest * Quaternion.Euler(0f, 0f, sway * 0.45f - hipShift + lean);
                // 숨쉬기 리듬에 맞춰 상체가 살짝 오르내린다
                spine.localPosition = spinePosition + new Vector3(0f, (breath - 0.5f) * 2f * bodyBob, 0f);
            }
            if (chest)
            {
                chest.localRotation = chestRest * Quaternion.Euler(0f, 0f, sway - lean);
                chest.localScale = chestScale + new Vector3(breathingScale * breath * 0.35f, breathingScale * breath, 0f);
            }
            if (neck) neck.localRotation = neckRest * Quaternion.Euler(0f, 0f, -sway * 0.55f);
            if (head) head.localRotation = headRest * Quaternion.Euler(0f, 0f, -Mathf.Sin(phase + 0.35f) * headFollowDegrees);
            var skirtSway = Mathf.Sin(phase * 0.92f + 1.1f);
            if (skirtCenter) skirtCenter.localRotation = skirtCenterRest * Quaternion.Euler(0f, 0f, skirtSway * 0.55f);
            if (skirtLeft) skirtLeft.localRotation = skirtLeftRest * Quaternion.Euler(0f, 0f, skirtSway * 0.85f);
            if (skirtRight) skirtRight.localRotation = skirtRightRest * Quaternion.Euler(0f, 0f, -skirtSway * 0.85f);
            // 다리를 번갈아 흔들면 발이 바닥에서 미끄러져 보여서 기본은 0. 발은 고정, 골반만 체중 이동한다
            var step = Mathf.Sin(phase * 0.72f + 0.2f) * legStepDegrees;
            float stretchLeft = 1f, stretchRight = 1f;
            var plantLeft = standing ? PlantAngle(legLeftPlanted, legLeftPoint, legLeftEnd, slide, hipShift, out stretchLeft) : 0f;
            var plantRight = standing ? PlantAngle(legRightPlanted, legRightPoint, legRightEnd, slide, hipShift, out stretchRight) : 0f;
            if (legLeft)
            {
                legLeft.localRotation = legLeftRest * Quaternion.Euler(0f, 0f, step + plantLeft - hipShift);
                legLeft.localScale = legLeftScale * stretchLeft;
            }
            if (legRight)
            {
                legRight.localRotation = legRightRest * Quaternion.Euler(0f, 0f, -step + plantRight - hipShift);
                legRight.localScale = legRightScale * stretchRight;
            }
            // 발은 다리가 돈 만큼 되돌려 바닥에 수평으로 남긴다
            if (footLeft && standing) footLeft.localRotation = footLeftRest * Quaternion.Euler(0f, 0f, -plantLeft);
            if (footRight && standing) footRight.localRotation = footRightRest * Quaternion.Euler(0f, 0f, -plantRight);
            UpdateEars();
            ApplyGesture();
            UpdateBust(phase);
            UpdateSwings();
            UpdateFlutters();
            if (shinSwing) shinSwing.localRotation = shinSwingRest * Quaternion.Euler(0f, 0f, Mathf.Sin(phase * 0.55f + 0.4f) * shinSwingDegrees);

            // 팔: 숨쉬기에 어깨가 살짝 들리고, 팔은 몸통보다 조금 늦게 따라 흔들리며, 손끝은 더 늦게 살랑인다
            // 팔 흔들림이 꺼져 있으면 팔을 건드리지 않는다. 단, 손 흔들기가 막 끝난 프레임에는 쉬는 자세로 한 번 되돌린다
            if (armSwayDegrees <= 0f && waveWeight <= 0f && !armsMoved) return;
            armsMoved = waveWeight > 0f;
            float shoulder = 0f, arm = 0f, hand = 0f;
            if (armSwayDegrees > 0f)
            {
                shoulder = (breath - 0.5f) * armSwayDegrees * 0.5f;
                arm = Mathf.Sin(phase - 0.6f) * armSwayDegrees;
                hand = Mathf.Sin(phase * 1.3f - 1.4f) * armSwayDegrees * 1.2f;
            }
            // 손 흔들기(wave): 올린 팔의 팔꿈치(arm 뼈)를 축으로 아래팔을 좌우로 흔들고, 손은 반 박자 늦게 더 꺾인다
            float waveArm = Mathf.Sin(wavePhase) * waveDegrees * waveWeight;
            float waveHand = Mathf.Sin(wavePhase - 0.9f) * waveDegrees * 0.6f * waveWeight;
            float waveShoulder = waveDegrees * 0.12f * waveWeight; // 흔드는 동안 어깨가 살짝 들린다
            bool waveLeft = waveSide < 0;
            if (shoulderLeft) shoulderLeft.localRotation = shoulderLeftRest * Quaternion.Euler(0f, 0f, shoulder + (waveLeft ? -waveShoulder : 0f));
            if (shoulderRight) shoulderRight.localRotation = shoulderRightRest * Quaternion.Euler(0f, 0f, -shoulder + (waveLeft ? 0f : waveShoulder));
            if (armLeft) armLeft.localRotation = armLeftRest * Quaternion.Euler(0f, 0f, arm + (waveLeft ? waveArm : 0f));
            if (armRight) armRight.localRotation = armRightRest * Quaternion.Euler(0f, 0f, arm * 0.8f + (waveLeft ? 0f : waveArm));
            if (handLeft) handLeft.localRotation = handLeftRest * Quaternion.Euler(0f, 0f, hand + (waveLeft ? waveHand : 0f));
            if (handRight) handRight.localRotation = handRightRest * Quaternion.Euler(0f, 0f, -hand + (waveLeft ? 0f : waveHand));
        }
    }
}
