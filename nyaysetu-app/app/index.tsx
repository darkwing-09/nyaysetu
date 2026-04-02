import React, { useState, useEffect, useRef } from 'react';
import { View, Text, TextInput, ScrollView, StyleSheet, TouchableOpacity, Animated, ActivityIndicator, SafeAreaView, Dimensions, KeyboardAvoidingView, Platform } from 'react-native';
import axios from 'axios';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Ionicons } from '@expo/vector-icons';

const API_URL = 'https://eighty-jokes-stand.loca.lt/api/v1';
axios.defaults.headers.common['Bypass-Tunnel-Reminder'] = 'true';

const { width } = Dimensions.get('window');
const DRAWER_WIDTH = width * 0.7;

export default function App() {
  const [token, setToken] = useState<string | null>(null);
  const [currentScreen, setCurrentScreen] = useState('Home');
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const drawerAnimation = useRef(new Animated.Value(-DRAWER_WIDTH)).current;
  
  // Auth State
  const [email, setEmail] = useState('test@example.com');
  const [password, setPassword] = useState('password123');
  const [authLoading, setAuthLoading] = useState(false);
  
  // AI State
  const [aiQuery, setAiQuery] = useState('');
  const [aiMessages, setAiMessages] = useState<{role: 'user'|'ai', text: string}[]>([]);
  const [aiLoading, setAiLoading] = useState(false);
  
  // Complaint State
  const [complaintDesc, setComplaintDesc] = useState('');
  const [complaintId, setComplaintId] = useState('');
  const [complaintLoading, setComplaintLoading] = useState(false);

  // FIR State
  const [firResponse, setFirResponse] = useState<any>(null);
  const [firLoading, setFirLoading] = useState(false);

  // Lawyers State
  const [lawyers, setLawyers] = useState<any[]>([]);

  useEffect(() => {
    const loadToken = async () => {
      const storedToken = await AsyncStorage.getItem('jwt_token');
      if (storedToken) {
        setToken(storedToken);
      }
    };
    loadToken();
  }, []);

  const toggleDrawer = () => {
    const toValue = isDrawerOpen ? -DRAWER_WIDTH : 0;
    Animated.timing(drawerAnimation, {
      toValue,
      duration: 300,
      useNativeDriver: true,
    }).start();
    setIsDrawerOpen(!isDrawerOpen);
  };

  const navigate = (screen: string) => {
    setCurrentScreen(screen);
    if(isDrawerOpen) toggleDrawer();
    if(screen === 'Lawyers') fetchLawyers();
  };

  const login = async () => {
    setAuthLoading(true);
    try {
      const res = await axios.post(`${API_URL}/auth/login`, { email, password });
      const accessToken = res.data.access_token;
      setToken(accessToken);
      await AsyncStorage.setItem('jwt_token', accessToken);
    } catch (e) {
      await register();
    }
    setAuthLoading(false);
  };

  const register = async () => {
    try {
      await axios.post(`${API_URL}/auth/register`, {
        email, password, full_name: 'Test Native', phone: '1231231234'
      });
      const res = await axios.post(`${API_URL}/auth/login`, { email, password });
      const accessToken = res.data.access_token;
      setToken(accessToken);
      await AsyncStorage.setItem('jwt_token', accessToken);
    } catch (e) {
      alert('Register failed');
    }
  };

  const logout = async () => {
    setToken(null);
    await AsyncStorage.removeItem('jwt_token');
    setCurrentScreen('Home');
  };

  const askAI = async () => {
    if (!aiQuery.trim()) return;
    const q = aiQuery;
    setAiMessages(prev => [...prev, { role: 'user', text: q }]);
    setAiQuery('');
    setAiLoading(true);
    try {
      const res = await axios.post(`${API_URL}/ai/query`, { query: q }, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setAiMessages(prev => [...prev, { role: 'ai', text: res.data.response }]);
    } catch (e) {
      setAiMessages(prev => [...prev, { role: 'ai', text: 'Error connecting to AI.' }]);
    }
    setAiLoading(false);
  };

  const createComplaint = async () => {
    if (!complaintDesc.trim()) return alert("Enter complaint description");
    setComplaintLoading(true);
    try {
      const res = await axios.post(`${API_URL}/complaints/create`, {
        title: 'App Complaint',
        description: complaintDesc,
        input_type: 'manual',
        incident_district: 'Mumbai'
      }, { headers: { Authorization: `Bearer ${token}` } });
      setComplaintId(res.data.id);
      alert('Complaint Created Successfully!');
      navigate('FIRs'); // Auto navigate to FIR generation
    } catch (e) {
      alert('Complaint creation failed');
    }
    setComplaintLoading(false);
  };

  const generateFIR = async () => {
    if(!complaintId) return alert("Create complaint first");
    setFirLoading(true);
    try {
      const res = await axios.post(`${API_URL}/fir/generate`, {
        complaint_id: complaintId
      }, { headers: { Authorization: `Bearer ${token}` } });
      setFirResponse(res.data);
    } catch (e) {
      alert('FIR generation failed');
    }
    setFirLoading(false);
  };

  const fetchLawyers = async () => {
    try {
      const res = await axios.get(`${API_URL}/lawyers/search`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setLawyers(res.data);
    } catch (e) {
      console.log('Failed fetching lawyers');
    }
  }

  if (!token) {
    return (
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : 'height'} style={styles.authContainer}>
        <View style={styles.authCard}>
          <Text style={styles.authTitle}>NyayaSetu</Text>
          <Text style={styles.authSubtitle}>Access legal services instantly</Text>
          <TextInput style={styles.authInput} value={email} onChangeText={setEmail} placeholder="Email" placeholderTextColor="#888" autoCapitalize="none" />
          <TextInput style={styles.authInput} value={password} onChangeText={setPassword} placeholder="Password" placeholderTextColor="#888" secureTextEntry />
          <TouchableOpacity style={styles.primaryButton} onPress={login} disabled={authLoading}>
            {authLoading ? <ActivityIndicator color="#fff" /> : <Text style={styles.primaryButtonText}>Login / Register</Text>}
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    );
  }

  return (
    <SafeAreaView style={styles.appContainer}>
      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity onPress={toggleDrawer} style={styles.menuIcon}>
          <Ionicons name="menu" size={28} color="#fff" />
        </TouchableOpacity>
        <Text style={styles.headerTitle}>NyayaSetu</Text>
        <View style={{width: 28}} /> 
      </View>

      {/* Main Content Area */}
      <View style={styles.mainContent}>
        {currentScreen === 'Home' && (
          <ScrollView contentContainerStyle={styles.scrollPage}>
            <Text style={styles.pageTitle}>Welcome to NyayaSetu</Text>
            <View style={styles.card}>
                <Ionicons name="shield-checkmark" size={40} color="#2b5cff" />
                <Text style={styles.cardTitle}>Legal AI Assistant</Text>
                <Text style={styles.cardDesc}>Ask any legal questions and get RAG powered Indian Law insights instantly.</Text>
                <TouchableOpacity style={styles.outlineButton} onPress={() => navigate('AI Assistant')}>
                  <Text style={styles.outlineButtonText}>Ask AI</Text>
                </TouchableOpacity>
            </View>
            <View style={styles.card}>
                <Ionicons name="document-text" size={40} color="#2b5cff" />
                <Text style={styles.cardTitle}>File Complaint & FIR</Text>
                <Text style={styles.cardDesc}>Report incidents securely. AI automatically drafts structured FIRs matching BNS sections.</Text>
                <TouchableOpacity style={styles.outlineButton} onPress={() => navigate('File Complaint')}>
                  <Text style={styles.outlineButtonText}>File Complaint</Text>
                </TouchableOpacity>
            </View>
          </ScrollView>
        )}

        {currentScreen === 'AI Assistant' && (
          <View style={styles.chatContainer}>
            <ScrollView contentContainerStyle={styles.chatScroll}>
              {aiMessages.map((m, i) => (
                <View key={i} style={m.role === 'user' ? styles.chatUser : styles.chatBot}>
                  <Text style={m.role === 'user' ? styles.chatUserText : styles.chatBotText}>{m.text}</Text>
                </View>
              ))}
              {aiLoading && <ActivityIndicator color="#2b5cff" style={{margin: 10}}/>}
            </ScrollView>
            <View style={styles.chatInputContainer}>
              <TextInput style={styles.chatInput} value={aiQuery} onChangeText={setAiQuery} placeholder="Ask a legal question..." />
              <TouchableOpacity style={styles.sendButton} onPress={askAI}>
                <Ionicons name="send" size={20} color="#fff" />
              </TouchableOpacity>
            </View>
          </View>
        )}

        {currentScreen === 'File Complaint' && (
          <ScrollView contentContainerStyle={styles.scrollPage}>
            <Text style={styles.pageTitle}>File New Complaint</Text>
            <View style={styles.card}>
              <Text style={styles.label}>Incident Description</Text>
              <TextInput style={styles.textArea} value={complaintDesc} onChangeText={setComplaintDesc} placeholder="Describe the incident details securely..." multiline numberOfLines={5} />
              <TouchableOpacity style={styles.primaryButton} onPress={createComplaint} disabled={complaintLoading}>
                {complaintLoading ? <ActivityIndicator color="#fff" /> : <Text style={styles.primaryButtonText}>Submit Complaint</Text>}
              </TouchableOpacity>
            </View>
          </ScrollView>
        )}

        {currentScreen === 'FIRs' && (
          <ScrollView contentContainerStyle={styles.scrollPage}>
            <Text style={styles.pageTitle}>Generated FIRs</Text>
            {complaintId ? (
              <View style={styles.card}>
                <Text style={styles.label}>Pending Draft for Complaint ID: {complaintId.substring(0,8)}</Text>
                <TouchableOpacity style={styles.primaryButton} onPress={generateFIR} disabled={firLoading}>
                  {firLoading ? <ActivityIndicator color="#fff" /> : <Text style={styles.primaryButtonText}>Generate AI FIR Draft</Text>}
                </TouchableOpacity>
              </View>
            ) : <Text style={styles.infoText}>No complaints pending for FIR generation.</Text>}
            
            {firResponse && (
               <View style={styles.card}>
                 <Text style={styles.firSectionTitle}>FIR Status: <Text style={{color:'green'}}>{firResponse.status.toUpperCase()}</Text></Text>
                 <Text style={styles.label}>Incident Summary:</Text>
                 <Text style={styles.bodyText}>{firResponse.incident_summary}</Text>
                 
                 <Text style={[styles.label, {marginTop:15}]}>Applicable BNS Sections:</Text>
                 {firResponse.mapped_bns_sections?.map((sec: string, idx: number) => (
                   <Text key={idx} style={styles.bulletText}>• {sec}</Text>
                 ))}
               </View>
            )}
          </ScrollView>
        )}

        {currentScreen === 'Lawyers' && (
          <ScrollView contentContainerStyle={styles.scrollPage}>
            <Text style={styles.pageTitle}>Legal Counsel Directory</Text>
            {lawyers.map((l, i) => (
              <View key={i} style={styles.lawyerCard}>
                <View style={styles.lawyerHeader}>
                  <View style={styles.avatar}><Ionicons name="person" size={24} color="#fff" /></View>
                  <View style={styles.lawyerInfo}>
                    <Text style={styles.lawyerName}>Lawyer ID: {l.id.substring(0,6)}</Text>
                    <Text style={styles.lawyerExp}>Experience: {l.experience_years} Years</Text>
                  </View>
                </View>
                <Text style={styles.label}>Specializations:</Text>
                <Text style={styles.bodyText}>{l.specializations?.join(', ') || 'General'}</Text>
                <Text style={styles.label}>Bar Council ID: {l.bar_council_id}</Text>
                <TouchableOpacity style={styles.outlineButton}>
                  <Text style={styles.outlineButtonText}>Contact</Text>
                </TouchableOpacity>
              </View>
            ))}
          </ScrollView>
        )}
      </View>

      {/* Drawer Overlay */}
      {isDrawerOpen && (
        <TouchableOpacity style={styles.drawerOverlay} activeOpacity={1} onPress={toggleDrawer} />
      )}
      
      {/* Drawer */}
      <Animated.View style={[styles.drawer, { transform: [{ translateX: drawerAnimation }] }]}>
        <View style={styles.drawerHeader}>
          <Text style={styles.drawerTitle}>Menu</Text>
        </View>
        {['Home', 'AI Assistant', 'File Complaint', 'FIRs', 'Lawyers'].map((item) => (
          <TouchableOpacity key={item} style={[styles.drawerItem, currentScreen === item && styles.drawerItemActive]} onPress={() => navigate(item)}>
            <Text style={[styles.drawerItemText, currentScreen === item && styles.drawerItemTextActive]}>{item}</Text>
          </TouchableOpacity>
        ))}
        <TouchableOpacity style={[styles.drawerItem, {marginTop:'auto', marginBottom:30}]} onPress={logout}>
          <Text style={[styles.drawerItemText, {color: 'red'}]}>Logout</Text>
        </TouchableOpacity>
      </Animated.View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  // Auth
  authContainer: { flex: 1, backgroundColor: '#f0f4f8', justifyContent: 'center', padding: 20 },
  authCard: { backgroundColor: '#fff', padding: 25, borderRadius: 15, elevation: 5, shadowColor: '#000', shadowOffset: {width:0, height:2}, shadowOpacity: 0.1, shadowRadius: 8 },
  authTitle: { fontSize: 28, fontWeight: '800', color: '#1a1a2e', textAlign: 'center', marginBottom: 5 },
  authSubtitle: { fontSize: 14, color: '#666', textAlign: 'center', marginBottom: 25 },
  authInput: { backgroundColor: '#f8f9fa', borderWidth: 1, borderColor: '#e1e5eb', padding: 15, borderRadius: 10, marginBottom: 15, fontSize: 16 },

  // App Structure
  appContainer: { flex: 1, backgroundColor: '#f4f6f9' },
  header: { backgroundColor: '#1a1a2e', flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 15, paddingVertical: 15, paddingTop: Platform.OS === 'ios' ? 50 : 15 },
  menuIcon: { padding: 5 },
  headerTitle: { color: '#fff', fontSize: 20, fontWeight: '700' },
  mainContent: { flex: 1 },
  scrollPage: { padding: 20 },
  pageTitle: { fontSize: 24, fontWeight: '700', color: '#1a1a2e', marginBottom: 20 },
  infoText: { color: '#666', fontStyle: 'italic' },

  // Shared Components
  primaryButton: { backgroundColor: '#2b5cff', padding: 15, borderRadius: 10, alignItems: 'center', marginTop: 10 },
  primaryButtonText: { color: '#fff', fontWeight: '700', fontSize: 16 },
  outlineButton: { borderWidth: 1, borderColor: '#2b5cff', padding: 12, borderRadius: 10, alignItems: 'center', marginTop: 15 },
  outlineButtonText: { color: '#2b5cff', fontWeight: '700', fontSize: 16 },
  
  card: { backgroundColor: '#fff', padding: 20, borderRadius: 15, marginBottom: 20, elevation: 2, shadowColor: '#000', shadowOffset: {width:0, height:1}, shadowOpacity: 0.05, shadowRadius: 5 },
  cardTitle: { fontSize: 18, fontWeight: '700', color: '#1a1a2e', marginTop: 15, marginBottom: 5 },
  cardDesc: { color: '#666', lineHeight: 22 },
  label: { fontSize: 14, fontWeight: '600', color: '#555', marginBottom: 8 },
  bodyText: { color: '#333', lineHeight: 22, backgroundColor:'#f9f9fb', padding:10, borderRadius:8 },
  bulletText: { color: '#333', lineHeight: 22, marginLeft: 10 },
  textArea: { backgroundColor: '#f8f9fa', borderWidth: 1, borderColor: '#e1e5eb', padding: 15, borderRadius: 10, fontSize: 16, textAlignVertical: 'top' },
  
  firSectionTitle: { fontSize: 16, fontWeight: 'bold', marginBottom: 15},

  // AI Chat
  chatContainer: { flex: 1, backgroundColor: '#f4f6f9' },
  chatScroll: { padding: 15, paddingBottom: 20 },
  chatUser: { backgroundColor: '#2b5cff', alignSelf: 'flex-end', padding: 12, borderRadius: 15, borderBottomRightRadius: 0, maxWidth: '80%', marginBottom: 10},
  chatUserText: { color: '#fff', fontSize: 15 },
  chatBot: { backgroundColor: '#fff', alignSelf: 'flex-start', padding: 15, borderRadius: 15, borderBottomLeftRadius: 0, maxWidth: '90%', marginBottom: 10, borderWidth: 1, borderColor: '#eee' },
  chatBotText: { color: '#1a1a2e', fontSize: 15, lineHeight: 22 },
  chatInputContainer: { flexDirection: 'row', padding: 10, backgroundColor: '#fff', borderTopWidth: 1, borderColor: '#eee', alignItems: 'center' },
  chatInput: { flex: 1, backgroundColor: '#f0f4f8', paddingHorizontal: 15, paddingVertical: 10, borderRadius: 20, fontSize: 15, marginRight: 10 },
  sendButton: { backgroundColor: '#2b5cff', width: 40, height: 40, borderRadius: 20, justifyContent: 'center', alignItems: 'center' },

  // Lawyers
  lawyerCard: { backgroundColor: '#fff', padding: 20, borderRadius: 15, marginBottom: 15, borderWidth: 1, borderColor: '#eee' },
  lawyerHeader: { flexDirection: 'row', alignItems: 'center', marginBottom: 15 },
  avatar: { width: 50, height: 50, borderRadius: 25, backgroundColor: '#2b5cff', justifyContent: 'center', alignItems: 'center', marginRight: 15 },
  lawyerInfo: { flex: 1 },
  lawyerName: { fontSize: 16, fontWeight: '700', color: '#1a1a2e' },
  lawyerExp: { color: '#666', fontSize: 13, marginTop: 2 },

  // Drawer
  drawerOverlay: { position: 'absolute', top: 0, bottom: 0, left: 0, right: 0, backgroundColor: 'rgba(0,0,0,0.5)', zIndex: 10 },
  drawer: { position: 'absolute', top: 0, bottom: 0, left: 0, width: DRAWER_WIDTH, backgroundColor: '#fff', zIndex: 20, elevation: 10 },
  drawerHeader: { backgroundColor: '#1a1a2e', padding: 20, paddingTop: Platform.OS === 'ios' ? 60 : 40, marginBottom: 10 },
  drawerTitle: { color: '#fff', fontSize: 22, fontWeight: '800' },
  drawerItem: { paddingVertical: 15, paddingHorizontal: 20 },
  drawerItemActive: { backgroundColor: '#f0f4f8', borderLeftWidth: 4, borderColor: '#2b5cff' },
  drawerItemText: { fontSize: 16, color: '#333', fontWeight: '500' },
  drawerItemTextActive: { color: '#2b5cff', fontWeight: '700' }
});
