"""
One-time script to ingest anarcho-Islamic knowledge into UltraMemory.
Run: python ingest_anarcho_islam.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from agent.memory import AgentMemory

mem = AgentMemory()

# Condensed knowledge chunks from "The Way of Shura: A Practical Anarchist Muslim Guide"
# and "The Way of Shura: A Practical Guide for Muslim Communalism and Ecosocialism"

CHUNKS = [
    # -- Foundations --
    (
        "[Anarchist Islam: Tawhid as Anti-Hierarchy] "
        "Tawhid (divine unity) means no human being has divine authority over another. "
        "All sovereignty belongs to Allah alone. This delegitimizes kings claiming divine right, "
        "states claiming absolute authority, religious leaders claiming infallible interpretation, "
        "and any hierarchy presenting itself as sacred. Human authorities are always provisional, "
        "always subject to critique, always accountable to higher principles.",
        "foundations"
    ),
    (
        "[Anarchist Islam: Shura as Direct Democracy] "
        "Shura (consultation) is Quranic command, not optional: 'Their affair is consultation among themselves' (42:38). "
        "The Prophet regularly sought advice, changed plans based on consultation (Battle of Uhud, Treaty of Hudaybiyyah), "
        "and accepted correction from ordinary believers. Legitimate decisions emerge from collective deliberation, "
        "not top-down command. Leadership means facilitating consensus, not imposing will. "
        "Shura is not advisory—it is constitutive.",
        "foundations"
    ),
    (
        "[Anarchist Islam: Ta'awun as Mutual Aid] "
        "'Cooperate in righteousness and piety, but do not cooperate in sin and aggression' (5:2). "
        "This is a direct Islamic articulation of what Kropotkin called 'mutual aid'—the recognition that "
        "cooperation, not competition, is the basis of healthy community. Build networks of material support. "
        "Share resources. Create structures where people help each other directly, without mediation by state or market.",
        "foundations"
    ),
    (
        "[Anarchist Islam: Anti-Taghut] "
        "The Quran commands rejection of taghut—tyrannical, illegitimate authority that sets itself up as rival to divine guidance. "
        "'There is no compulsion in religion... whoever disbelieves in taghut and believes in Allah has grasped the most trustworthy handhold' (2:256). "
        "Resisting oppressive authority is not rebellion against divine order—it IS divine order. "
        "Submission to tyranny is the real deviation from fitra.",
        "foundations"
    ),
    (
        "[Anarchist Islam: Adalah and Justice] "
        "'Stand firmly for justice, as witnesses for Allah, even if against yourselves, your parents, or your relatives' (4:135). "
        "Justice in Islam is not procedural but substantive—actual fairness in distribution, treatment, and opportunity. "
        "Systems must be evaluated by their outcomes, not their formal properties. "
        "A 'legal' system that produces injustice is illegitimate.",
        "foundations"
    ),
    (
        "[Anarchist Islam: Amanah and Stewardship] "
        "Humans are trustees (khulafa) of the earth, not owners. Resources belong to Allah and are held in trust for all creation. "
        "Private property is limited by communal need. Hoarding is explicitly prohibited. "
        "The earth and its resources cannot be owned absolutely. "
        "Khalifa means responsibility for flourishing, not permission to dominate.",
        "foundations"
    ),
    # -- Political Models --
    (
        "[Anarchist Islam: Constitution of Medina Model] "
        "The Prophet did not establish a theocratic state in Medina. He negotiated a confederal agreement among "
        "Muhajirun, Ansar, Jewish tribes, and others. Key features: each group maintained internal autonomy, "
        "mutual defense obligations, shared principles of justice, no single group dominating others, "
        "the Prophet as arbiter not ruler. This was federation, not empire.",
        "political"
    ),
    (
        "[Anarchist Islam: Prefigurative Politics] "
        "Build the world you want within the shell of the old. Create mutual aid networks, cooperatives, "
        "community gardens, skill-shares. These are not retreats from politics but the most important politics. "
        "Dual power: as alternatives grow stronger, they can increasingly replace state functions. "
        "Revolution as gradual transfer of social capacity from hierarchical to horizontal institutions.",
        "political"
    ),
    (
        "[Anarchist Islam: Intersectional Analysis] "
        "Islam's emphasis on justice requires attention to how different forms of oppression intersect and compound. "
        "Palestinian solidarity must include solidarity with Black liberation. Economic justice work must address gender dynamics. "
        "Anti-imperialism must include critique of Muslim-majority state oppression. "
        "Environmental justice must center indigenous and Global South voices.",
        "political"
    ),
    # -- Economics --
    (
        "[Anarchist Islam: Cooperative Economics] "
        "Islamic critique of capitalism: prohibition of riba (interest/usury) strikes at the heart of capitalism—money should not generate money. "
        "Hoarding wealth (kanz) is explicitly condemned (9:34). 'Do not consume one another's wealth unjustly' (2:188). "
        "Worker cooperatives embody Islamic labor ethics: 'Pay the worker his wages before his sweat dries.' "
        "Community land trusts mirror waqf (endowment). Mutual credit systems comply with riba prohibition.",
        "economics"
    ),
    (
        "[Anarchist Islam: Degrowth and Sufficiency] "
        "'Richness is not having many possessions. Rather, true richness is the richness of the soul.' (Prophet, Bukhari). "
        "Islam teaches sufficiency, not accumulation. The Prophet lived simply despite having access to resources—chosen sufficiency. "
        "Degrowth means reducing consumption, shortening work, relocalizing, decommodifying, restoration. "
        "Capitalism requires endless growth on a finite planet—this is fasad.",
        "economics"
    ),
    # -- Ecology --
    (
        "[Anarchist Islam: Fitra as Ecological Principle] "
        "Fitra is the primordial human nature oriented toward truth, harmony, and right relationship with creation and Creator (30:30). "
        "Our natural state is not fallen or corrupt—the corruption comes from social systems, from what is imposed upon us. "
        "Communal orientation, ecological embeddedness, inclination toward justice, recognition of the sacred—all are fitra. "
        "Anarchism and ecosocialism are attempts to return to fitra.",
        "ecology"
    ),
    (
        "[Anarchist Islam: Fasad and Ecological Crisis] "
        "'Corruption has appeared throughout the land and sea by what the hands of people have earned' (30:41). "
        "The ecological crisis is spiritual crisis. Climate destruction, mass extinction, toxification, deforestation—all fasad. "
        "The same systems that produce human oppression produce ecological destruction: capitalism, the state, patriarchy, colonialism. "
        "Liberation requires dismantling both together. Social ecology: hierarchy over humans and hierarchy over nature are the same disease.",
        "ecology"
    ),
    (
        "[Anarchist Islam: Khalifa as Ecological Stewardship] "
        "Khalifa responsibility includes conservation, restraint, restoration, and respect for all creation. "
        "All of creation praises Allah (17:44)—we are not the only beings with spiritual significance. "
        "'If the Hour is about to be established and one of you has a palm shoot in his hand, let him plant it.' "
        "Bioregional thinking, future generations, non-human voice, carrying capacity—all flow from khalifa. "
        "Water is sacred trust, not commodity. Food sovereignty against industrial agriculture's fasad.",
        "ecology"
    ),
    # -- Social Relations --
    (
        "[Anarchist Islam: Restorative Justice] "
        "Islamic justice historically emphasized restoration over punishment. Diya (compensation) over qisas (retaliation) was preferred. "
        "'The recompense for an injury is an injury equal thereto; but if a person forgives and makes reconciliation, "
        "his reward is due from Allah' (42:40). Circle processes, mediation, accountability without exile, addressing root causes. "
        "Community-based justice, not outsourced to impersonal state.",
        "social"
    ),
    (
        "[Anarchist Islam: Beyond Individualism and Collectivism] "
        "Islamic fitra transcends the false Western choice between liberal individualism and authoritarian collectivism. "
        "Persons are real (each soul accountable to Allah), persons are relational (constituted by relationships), "
        "community serves persons (enables flourishing), persons serve community (have obligations). "
        "The assembly embodies this: individuals deliberating together, each voice valued, "
        "decisions binding but dissent respected and individual conscience honored.",
        "social"
    ),
    # -- Spiritual Practice --
    (
        "[Anarchist Islam: Spiritual Grounding for Struggle] "
        "Salah interrupts capitalism's demands, grounds spirituality in embodiment, orients us toward ummah. "
        "Dhikr cultivates ecological awareness—mindful presence in nature as manifestation of divine creativity. "
        "Fasting trains solidarity with the hungry, restraint, disruption of consumption patterns. "
        "Zakat is obligation not charity—the right of the poor in the wealth of those with surplus. "
        "Maintain prayer especially in periods of intense activism—movements that neglect spiritual practice burn out.",
        "spiritual"
    ),
    (
        "[Anarchist Islam: The Long View and Tawakkul] "
        "The Prophet worked for decades with limited success before Medina. Many prophets 'failed' by worldly measure. "
        "We are not responsible for outcomes—we are responsible for faithful effort. Results are with Allah. "
        "Sabr (patience): transformation takes generations. We plant trees whose shade we will not sit in. "
        "Tawakkul (trust): act fully, then trust Allah with outcomes. Joy in the struggle itself. "
        "Even at the end, even without hope of harvest—plant anyway.",
        "spiritual"
    ),
    # -- Communalism --
    (
        "[Anarchist Islam: Communalism and Islamic Resonance] "
        "Communalism (Bookchin, Rojava) aligns with Islamic principles: "
        "municipal assembly = shura, confederation = Constitution of Medina model, "
        "social ecology = khalifa + fasad, direct democracy = ijma (consensus), "
        "anti-hierarchy = anti-taghut, communal economy = ta'awun + zakat + waqf, "
        "ecological restoration = khalifa responsibilities. "
        "Communalism offers practical forms for Islamic principles. Islam offers spiritual grounding for communalist practice.",
        "political"
    ),
    # -- Key Glossary --
    (
        "[Anarchist Islam: Key Concepts Glossary] "
        "Tawhid: divine unity, implies no human sovereignty. Shura: consultation, collective deliberation. "
        "Ta'awun: mutual aid, cooperation. Adalah: substantive justice. Amanah: trust, stewardship. "
        "Taghut: false/tyrannical authority to be rejected. Fitra: primordial nature toward harmony. "
        "Fasad: corruption, ecological/moral degradation. Khalifa: steward/trustee of creation. "
        "Riba: usury/interest, prohibited. Waqf: endowment for perpetual benefit. Hima: protected commons. "
        "Ijma: consensus. Ijtihad: independent reasoning. Maqasid: purposes of Islamic law. "
        "Mizan: balance/equilibrium in creation. Tawakkul: trust in Allah while acting.",
        "reference"
    ),
]

print(f"Ingesting {len(CHUNKS)} knowledge chunks into UltraMemory...")
success = 0
for i, (text, session) in enumerate(CHUNKS):
    print(f"  [{i+1}/{len(CHUNKS)}] {text[:60]}...")
    result = mem.ingest_text(text, session=f"anarcho-islam-{session}")
    if result.get("success"):
        success += 1
    else:
        print(f"    FAILED: {result.get('stderr', '')[:100]}")

print(f"\nDone: {success}/{len(CHUNKS)} chunks ingested successfully.")
