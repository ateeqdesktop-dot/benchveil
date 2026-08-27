# Benchveil — Architecture Decision Record

## Product vision

Benchveil هو **طبقة تبادل نتائج** لا **مخزن مطالبات**. يتيح لمطوري وكلاء الذكاء الاصطناعي نشر نتائج benchmark قابلة للتحقق دون نشر المدخلات أو المخرجات الحساسة. يحتفظ الفريق بالحالات الخام محليًا، بينما ينشر manifest ثابتًا، ومعرفات حالات مشتقة من HMAC، وقياسات مجمعة، وبصمة للبيئة، وتوقيعًا اختياريًا.

## Target users and use cases

المستخدم الأول هو فريق يبني agent ويحتاج إلى مقارنة نسخة candidate مع baseline قبل الدمج. الاستخدامات الأساسية هي إنشاء حزمة من حالات محلية، تشغيل evaluator خارجي أو محلي ثم استيراد النتائج، التحقق من أن الحزمة لم تعدّل، مقارنة تشغيلين مع حدود تراجع، وإخراج تقرير يفهمه المطور وGitHub Actions.

## Architecture

سيكون المشروع Python 3.11+، بمكتبة داخلية صغيرة وواجهة CLI مبنية على stdlib قدر الإمكان. هذا يحد سطح الهجوم، يجعل التشغيل offline سهلًا، ويجعل الحزمة قابلة للتثبيت في CI دون قاعدة بيانات أو خدمة مركزية.

| الطبقة | المسؤولية | قرار التصميم |
|---|---|---|
| `model` | نماذج manifest/case/result/report | dataclasses وvalidation صريح |
| `canonical` | تطبيع JSON والبصمات | ترتيب مفاتيح، UTF-8، separators ثابتة |
| `privacy` | HMAC IDs وredaction وDP noise | لا تُحفظ المدخلات الخام في الحزمة |
| `signing` | Ed25519 عند توفر cryptography | التوقيع اختياري، والتحقق fail-closed عند طلبه |
| `bundle` | كتابة وقراءة ZIP آمن | منع path traversal، manifest أولًا، hashes لكل ملف |
| `compare` | فروق metrics وحدود regression | قواعد deterministic وقابلة للتفسير |
| `reports` | Markdown/JUnit/SARIF | مخرجات CI قياسية دون خدمة خارجية |
| `cli` | أوامر المستخدم | `init`, `record`, `pack`, `verify`, `compare`, `report`, `keygen` |

## Data flow

الحالات الخام تبقى في workspace المحلي. `record` يستخلص metadata الضرورية فقط ويحسب `case_id = HMAC(secret, canonical(case_identity))`. `pack` يجمع manifest والنتائج والـ metrics ويحسب hashes ثم يكتب ZIP حتميًا. `verify` يقرأ الحزمة ويعيد حساب كل hash ويتحقق من schema والتوقيع. `compare` يطابق الحالات بواسطة case IDs ويحسب الفروق والنسب وحدود الفشل. `report` يحوّل القرار إلى Markdown وJUnit وSARIF.

```text
local cases + evaluator results
          │
          ▼
   normalize / redact / HMAC IDs
          │
          ▼
 deterministic manifest + metrics + hashes
          │
          ▼
 signed .benchveil.zip ──► verify offline
          │                         │
          └──────────────► compare baseline/candidate
                                      │
                           Markdown / JUnit / SARIF
```

## Security and privacy model

الخصوصية ليست ادعاءً مطلقًا. Benchveil يمنع تسرب النص الخام افتراضيًا، لكنه لا يضمن anonymity إذا كانت القياسات أو أسماء الحالات فريدة جدًا. لذلك يُخزّن case IDs مشتقة من secret لا hash مباشر، ويمنع الحقول غير المسموح بها، ويعرض تحذيرًا عند نشر metadata عالية الحساسية. لا يُنفذ أي محتوى من الحزمة، ولا يسمح ZIP traversal، ولا يثق في المسارات أو الـ timestamps القادمة من الأرشيف.

التوقيع يثبت سلامة الحزمة وهوية المفتاح، ولا يثبت صحة evaluator أو صدق البيانات. يصرّح التقرير بهذه الحدود. التشفير خارج النطاق في MVP؛ من يحتاج سرية المحتوى لا ينشره أصلًا، ومن يحتاج مشاركة سرية يمكنه إضافة تشفير envelope مستقبلًا.

## Reliability and error flow

كل أمر يعيد exit code ثابتًا: `0` نجاح، `1` regression أو فشل تحقق متوقع، `2` input/config error، و`3` security/integrity error. الأخطاء تُعرض برسالة قصيرة للمستخدم وتفصيل منظم في التقرير. لا يُسمح بالنجاح الصامت عند غياب manifest أو اختلاف schema أو فشل hash.

## Performance and scalability

التصميم streaming قدر الإمكان عند بناء ZIP وحساب hashes. لا توجد قاعدة بيانات في MVP، والحد الطبيعي هو حجم ملف الحزمة ومساحة القرص. يمكن إضافة object storage أو registry لاحقًا دون تغيير صيغة الحزمة. المقارنة O(n) باستخدام فهرس case IDs، والتقارير O(n metrics).

## Test strategy

سيغطي الاختبار canonicalization الحتمية، HMAC stability، redaction، ZIP traversal، hash tampering، signature verification، schema rejection، comparison thresholds، differential privacy bounds، وتقارير JUnit/SARIF. ستوجد fixtures صغيرة committed، وproperty-style tests للحالات العشوائية إن توفرت Hypothesis، واختبار CLI subprocess واحد على الأقل. ستُقاس قابلية إعادة الإنتاج بإعادة إنشاء الحزمة مرتين ومقارنة digest.

## MVP acceptance criteria

يُعد MVP ناجحًا عندما يمكن للمستخدم إنشاء حزمة من fixture محلي، التحقق منها offline، اكتشاف تعديل byte واحد، مقارنة baseline/candidate وإظهار regression مع exit code 1، توليد التقارير الثلاثة، وتشغيل كل ذلك دون API key أو LLM أو قاعدة بيانات. يجب أن يتضمن المستودع مثالًا قابلًا للنسخ، schema، threat model، CONTRIBUTING، SECURITY، وGitHub Action.

## Roadmap

بعد MVP يمكن إضافة adapters لـ OpenTelemetry وLangfuse، معايرة intervals، differential privacy متقدمة مثل Laplace مع accounting، نشر registry اختياري، مفاتيح OIDC من GitHub Actions، وواجهات Rust/TypeScript تقرأ نفس صيغة Benchveil.
