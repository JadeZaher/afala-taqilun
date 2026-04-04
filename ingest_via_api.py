"""Ingest anarcho-Islam knowledge chunks via UltraMemory REST API (faster than CLI)."""
import httpx
import sys
import time

URL = "http://127.0.0.1:8642"

CHUNKS = [
    ("[Anarchist Islam: Tawhid as Anti-Hierarchy] Tawhid (divine unity) means no human being has divine authority over another. All sovereignty belongs to Allah alone. This delegitimizes kings, states, religious leaders claiming infallible interpretation, and any hierarchy presenting itself as sacred.", "anarcho-islam-foundations"),
    ("[Anarchist Islam: Shura as Direct Democracy] Shura is Quranic command, not optional: 'Their affair is consultation among themselves' (42:38). The Prophet changed plans based on consultation and accepted correction from ordinary believers. Legitimate decisions emerge from collective deliberation.", "anarcho-islam-foundations"),
    ("[Anarchist Islam: Ta'awun as Mutual Aid] 'Cooperate in righteousness and piety, but do not cooperate in sin and aggression' (5:2). This is a direct Islamic articulation of what Kropotkin called mutual aid. Build networks of material support without mediation by state or market.", "anarcho-islam-foundations"),
    ("[Anarchist Islam: Anti-Taghut] The Quran commands rejection of taghut—tyrannical authority. 'Whoever disbelieves in taghut and believes in Allah has grasped the most trustworthy handhold' (2:256). Resisting oppressive authority IS divine order. Submission to tyranny is the real deviation.", "anarcho-islam-foundations"),
    ("[Anarchist Islam: Adalah and Justice] 'Stand firmly for justice, even against yourselves' (4:135). Justice in Islam is substantive—actual fairness in distribution and treatment. Systems must be evaluated by outcomes, not formal properties.", "anarcho-islam-foundations"),
    ("[Anarchist Islam: Amanah and Stewardship] Humans are trustees (khulafa) of the earth, not owners. Private property is limited by communal need. Hoarding is prohibited. The earth cannot be owned absolutely.", "anarcho-islam-foundations"),
    ("[Anarchist Islam: Constitution of Medina] The Prophet negotiated a confederal agreement: each group maintained internal autonomy, mutual defense, shared justice principles, no single group dominating. Federation, not empire.", "anarcho-islam-political"),
    ("[Anarchist Islam: Prefigurative Politics] Build the world you want within the shell of the old. Mutual aid networks, cooperatives, community gardens. These are not retreats from politics but the most important politics.", "anarcho-islam-political"),
    ("[Anarchist Islam: Cooperative Economics] Prohibition of riba strikes at the heart of capitalism. Worker cooperatives embody Islamic labor ethics. Community land trusts mirror waqf. Mutual credit systems comply with riba prohibition.", "anarcho-islam-economics"),
    ("[Anarchist Islam: Degrowth and Sufficiency] 'True richness is the richness of the soul' (Bukhari). Islam teaches sufficiency, not accumulation. Degrowth means reducing consumption, shortening work, relocalizing, restoration.", "anarcho-islam-economics"),
    ("[Anarchist Islam: Fitra as Ecological Principle] Fitra is primordial human nature oriented toward truth and harmony (30:30). Social systems of domination produce deviation. Anarchism and ecosocialism are attempts to return to fitra.", "anarcho-islam-ecology"),
    ("[Anarchist Islam: Fasad and Ecological Crisis] 'Corruption has appeared by what the hands of people have earned' (30:41). The ecological crisis is spiritual crisis. Same systems that produce human oppression produce ecological destruction.", "anarcho-islam-ecology"),
    ("[Anarchist Islam: Khalifa as Ecological Stewardship] All creation praises Allah (17:44). Khalifa responsibility includes conservation, restraint, restoration. 'If the Hour is about to be established and you have a palm shoot, plant it.' Water is sacred trust, not commodity.", "anarcho-islam-ecology"),
    ("[Anarchist Islam: Restorative Justice] Diya (compensation) over qisas (retaliation). 'If a person forgives and makes reconciliation, his reward is from Allah' (42:40). Circle processes, mediation, accountability without exile.", "anarcho-islam-social"),
    ("[Anarchist Islam: Beyond Individualism and Collectivism] Islamic fitra transcends the false Western choice. Persons are real and relational. Community serves persons, persons serve community. The assembly: individuals deliberating together, each voice valued.", "anarcho-islam-social"),
    ("[Anarchist Islam: Spiritual Grounding] Salah interrupts capitalism's demands. Dhikr cultivates ecological awareness. Fasting trains solidarity with the hungry. Zakat is obligation not charity. Maintain prayer especially during activism.", "anarcho-islam-spiritual"),
    ("[Anarchist Islam: The Long View] We are not responsible for outcomes—responsible for faithful effort. Sabr: transformation takes generations. Tawakkul: act fully, trust Allah with outcomes. Even without hope of harvest—plant anyway.", "anarcho-islam-spiritual"),
    ("[Anarchist Islam: Communalism and Islamic Resonance] Municipal assembly = shura. Confederation = Medina model. Social ecology = khalifa + fasad. Direct democracy = ijma. Anti-hierarchy = anti-taghut. Communal economy = ta'awun + zakat + waqf.", "anarcho-islam-political"),
    ("[Anarchist Islam: Key Concepts] Tawhid: divine unity. Shura: consultation. Ta'awun: mutual aid. Adalah: justice. Amanah: stewardship. Taghut: false authority. Fitra: primordial harmony. Fasad: corruption. Khalifa: trustee. Riba: usury. Waqf: endowment. Hima: commons. Tawakkul: trust in Allah.", "anarcho-islam-reference"),
    ("[Anarchist Islam: Intersectional Analysis] Islam's justice requires attention to intersecting oppressions. Palestinian solidarity must include Black liberation. Economic justice must address gender. Anti-imperialism must include critique of Muslim-majority state oppression.", "anarcho-islam-political"),
]

def main():
    print(f"Ingesting {len(CHUNKS)} chunks via REST API...")
    success = 0
    for i, (text, session) in enumerate(CHUNKS):
        print(f"  [{i+1}/{len(CHUNKS)}] {text[:50]}...")
        try:
            r = httpx.post(f"{URL}/api/ingest", json={
                "text": text,
                "session_key": session,
                "agent_id": "afala-taqilun",
            }, timeout=120)
            result = r.json()
            if r.status_code == 200:
                success += 1
                print(f"    OK: {result.get('memories_created', result.get('count', '?'))} memories")
            else:
                print(f"    FAIL: {result}")
        except Exception as e:
            print(f"    ERROR: {e}")
        time.sleep(1)
    
    print(f"\nDone: {success}/{len(CHUNKS)} chunks ingested.")

if __name__ == "__main__":
    main()
