import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Linking, SafeAreaView, ScrollView, Text, TouchableOpacity, View, StyleSheet } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import localUnit from './data/unit1.json';

// عنوان الـ backend: ضع هنا رابط النفق العام (cloudflared) بعد تشغيله.
// الهاتف لا يستطيع الوصول إلى 127.0.0.1 الخاص بحاسوبك.
export const API_URL = 'https://cost-prompt-bunny-cutting.trycloudflare.com';

type Question = { q: string; options: string[]; answer: number };
type Section = any;
type LessonSummary = { id: string; title: string };
type Lesson = { id: string; title: string; sections: Section[] };

// يحاول القراءة من الـ API، وإن فشل يستعمل الملف المحلي حتى يعمل التطبيق دون اتصال.
async function loadUnit(): Promise<{ unitTitle: string; lessons: Lesson[]; source: string }> {
  try {
    const listRes = await fetch(`${API_URL}/units/u1/lessons`);
    if (!listRes.ok) throw new Error('lessons list failed');
    const summaries: LessonSummary[] = await listRes.json();
    const lessons: Lesson[] = [];
    for (const s of summaries) {
      const r = await fetch(`${API_URL}/lessons/${s.id}`);
      if (!r.ok) throw new Error('lesson failed');
      lessons.push(await r.json());
    }
    return { unitTitle: 'Unit 1: Youth: Potential and Challenges', lessons, source: 'api' };
  } catch {
    return {
      unitTitle: `${localUnit.unit}: ${localUnit.title}`,
      lessons: localUnit.lessons as Lesson[],
      source: 'local',
    };
  }
}

// الروابط التي تبدأ بـ / (مثل /videos/u1-l1-gerund.mp4) تُقرأ من الخادم نفسه.
function resolveUrl(u: string) {
  return u && u.startsWith('/') ? API_URL + u : u;
}

// زر فيديو الشرح: يفتح الفيديو من الخادم في مشغّل الهاتف.
function VideoBlock({ uri, online }: { uri: string; online: boolean }) {
  if (!online) {
    return <Text style={styles.note}>فيديو الشرح كيتقرا من الخادم: شغّل الخادم والنفق، وحط الرابط ديالو فـ API_URL.</Text>;
  }
  return (
    <TouchableOpacity style={styles.videoBtn} onPress={() => Linking.openURL(uri)}>
      <Text style={styles.videoBtnText}>▶  شاهد فيديو الشرح</Text>
    </TouchableOpacity>
  );
}

// Quiz: يعرض الأسئلة ويحسب النتيجة.
function Quiz({ questions, onDone }: { questions: Question[]; onDone: () => void }) {
  const [index, setIndex] = useState(0);
  const [score, setScore] = useState(0);
  const [finished, setFinished] = useState(false);

  if (finished) {
    return (
      <View style={styles.box}>
        <Text style={styles.big}>النتيجة: {score} / {questions.length}</Text>
        <TouchableOpacity style={styles.btn} onPress={onDone}><Text style={styles.btnText}>متابعة</Text></TouchableOpacity>
      </View>
    );
  }
  const current = questions[index];
  const choose = (i: number) => {
    if (i === current.answer) setScore(score + 1);
    if (index + 1 < questions.length) setIndex(index + 1);
    else setFinished(true);
  };
  return (
    <View style={styles.box}>
      <Text style={styles.q}>{current.q}</Text>
      {current.options.map((o, i) => (
        <TouchableOpacity key={i} style={styles.option} onPress={() => choose(i)}>
          <Text>{o}</Text>
        </TouchableOpacity>
      ))}
    </View>
  );
}

// الأقسام تظهر بالتسلسل، ولا ينتقل التلميذ للقسم التالي إلا بعد إنهاء الحالي.
function LessonFlow({ sections, online, onExit }: { sections: Section[]; online: boolean; onExit: () => void }) {
  const [step, setStep] = useState(0);
  const section = sections[step];
  const next = () => (step + 1 < sections.length ? setStep(step + 1) : onExit());

  return (
    <ScrollView contentContainerStyle={styles.box}>
      <Text style={styles.title}>{section.title}</Text>
      {section.type === 'video' && <VideoBlock uri={resolveUrl(section.url)} online={online} />}
      {section.type === 'video' && !!section.summary && <Text style={styles.body}>{section.summary}</Text>}
      {section.type === 'text' && <Text style={styles.body}>{section.body}</Text>}
      {section.type === 'vocabulary' && section.items.map((it: any) => (
        <Text key={it.word} style={styles.body}>{it.word} : {it.meaning}</Text>
      ))}
      {section.type === 'pronunciation' && (
        <Text style={styles.body}>
          {'تمرين النطق: اقرأ الكلمات التالية بصوت عالٍ: ' + section.prompts.join(' ، ')}
          {'\n(التعرف على الصوت سيُضاف في الخطوة القادمة)'}
        </Text>
      )}
      {(section.type === 'quiz' || section.type === 'end_test') && (
        <Quiz key={step} questions={section.questions} onDone={next} />
      )}
      {section.type !== 'quiz' && section.type !== 'end_test' && (
        <TouchableOpacity style={styles.btn} onPress={next}><Text style={styles.btnText}>التالي</Text></TouchableOpacity>
      )}
    </ScrollView>
  );
}

export default function App() {
  const [loading, setLoading] = useState(true);
  const [unitTitle, setUnitTitle] = useState('');
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [source, setSource] = useState('');
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  useEffect(() => {
    loadUnit().then((d) => {
      setUnitTitle(d.unitTitle);
      setLessons(d.lessons);
      setSource(d.source);
      setLoading(false);
    });
  }, []);

  if (loading) {
    return <SafeAreaView style={styles.safe}><ActivityIndicator style={{ marginTop: 80 }} /></SafeAreaView>;
  }

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar style="auto" />
      {openIndex === null ? (
        <ScrollView contentContainerStyle={styles.box}>
          <Text style={styles.title}>{unitTitle}</Text>
          <Text style={styles.note}>مصدر المحتوى: {source === 'api' ? 'الخادم' : 'ملف محلي (بدون اتصال)'}</Text>
          {lessons.map((l, i) => (
            <TouchableOpacity key={l.id} style={styles.btn} onPress={() => setOpenIndex(i)}>
              <Text style={styles.btnText}>{l.title}</Text>
            </TouchableOpacity>
          ))}
        </ScrollView>
      ) : (
        <LessonFlow sections={lessons[openIndex].sections} online={source === 'api'} onExit={() => setOpenIndex(null)} />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#fff' },
  videoBtn: { padding: 18, backgroundColor: '#0B1F3F', borderRadius: 12, alignItems: 'center' },
  videoBtnText: { color: '#F6B93B', fontWeight: 'bold', fontSize: 18 },
  box: { padding: 20, gap: 12 },
  title: { fontSize: 20, fontWeight: 'bold' },
  big: { fontSize: 24, fontWeight: 'bold', textAlign: 'center' },
  body: { fontSize: 16, lineHeight: 24 },
  q: { fontSize: 18 },
  note: { color: '#666' },
  option: { padding: 12, borderWidth: 1, borderColor: '#ccc', borderRadius: 8 },
  btn: { padding: 14, backgroundColor: '#1d4ed8', borderRadius: 8, alignItems: 'center' },
  btnText: { color: '#fff', fontWeight: 'bold' },
});
