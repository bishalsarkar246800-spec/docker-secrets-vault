# ☕ 🔐 Containerized Secret Vault — Bilkul Zero Se Ekdam Desi & Aasan Guide

> **Chalo ek cup chai lete hain aur aaram se, bilkul seedhi aur desi bhasha mein baat karte hain. Koi bhari-bharkam technical words nahi, koi textbook definitions nahi. Bas aisi baatein jaise hum do dost aamne-saamne baith kar ek kahani sun rahe hon.**

---

## 1. Poore Project Ki Kahani (The Big Picture)

### Socho pehle hota kya tha (Asli Problem):
Maan lo ek dukaan ya company hai jismein 20 log kaam karte hain. Dukaan mein ek tijori hai jismein saare paise aur zaroori kagaz hain. 
* Pehle zamane mein kya hota tha? Dukaan ke maalik ne tijori ki chaabi (password) ek kagaz par likh kar office ke notice board par chipka di ya sabhi 20 logon ke WhatsApp group mein bhej di.
* Ab socho kitna bada khatra hai: 
  1. Koi bhi aate-jaate us kagaz ko dekh lega.
  2. Kal ko koi employee gusse mein naukri chhod kar gaya, toh raat ko aakar dukan loot sakta hai kyunki chaabi toh uske paas bhi thi!
  3. Kisi din tijori khuli mili, toh maalik ko pata hi nahi chalega ki kisne kholi thi—sab ek doosre par ilzaam lagayenge.

Companies mein software banate waqt yahi galti hoti hai. Developers bank ke passwords, database ke passwords apne code ke andar ya ek simple text file (`.env`) mein likh kar chhod dete hain. Galti se internet par leak ho jata hai aur company barbad ho jati hai.

### Humne kya banaya?
Humne banayi hai **ek Super-Smart Digital Tijori (Secret Vault)**.
Ab company ke kisi bhi bande ko asli password yaad rakhne ya kagaz par likhne ki zaroorat hi nahi hai!
1. Saare keemti passwords is ek tijori ke andar band rahenge.
2. Tijori ke bahar ek **haddi-tod security guard** khada hai.
3. Koi bhi password mangne aayega, toh guard pehle uska **ID card** check karega.
4. Tijori ke andar ek **jaadui machine** hai jo har mahine khud-ba-khud tala aur chaabi badal deti hai, taaki purane bande ke paas agar chaabi reh bhi gayi ho, toh woh kisi kaam ki na rahe!
5. Aur tijori ke bahar ek **munshi ji (register)** baithe hain jo har aane-jane wale ka naam, time aur chehra diary mein note kar lete hain.

---

## 2. Docker Ko Ekdam Aasaan Bhasha Mein Samjhao

Aksar log Docker sunte hi dar jate hain. Par Docker ka concept itna aasan hai ki tum hasoge!

### Docker kya hai aur iski zaroorat kyun padi?
Maan lo tumne ghar par ek bohot swadisht biryani banayi. Tumhare dost ne recipe maangi. Usne apne ghar banayi, par uski biryani jal gayi ya swad kharab ho gaya! Dost ne bola: *"Yaar teri recipe bekar hai!"* 
Tumne bola: *"Nahi bhai, mere ghar par gas ka chulha alag tha, mera bartan mota tha, meri dahi taazi thi, tere yahan saman alag tha isliye kharab hui."*

Computers mein bhi yahi hota hai: Ek programmer ke Mac laptop par code mast chalta hai, lekin jab wahi code doosre bande ke Windows laptop par chalate hain, toh error aa jata hai kyunki software settings alag hoti hain!

**Docker ka solution (Ready-made Tiffin Box):**
Docker ne kaha: *"Tum sirf recipe mat do. Tum apne chulhe, bartan, masale aur biryani — sabko ek airtight tiffin box mein pack karke bhej do!"*
Docker ek aisa **tiffin box** hai jismein Python, database, aur hamara code sab pehle se set hota hai. Ab yeh box chahe tumhare Mac par khule, Windows par khule ya America ke kisi supercomputer par — bilkul ek jaisa hi chalega!

### Laptop par Docker app kyun kholna padta hai?
Kyunki Docker app woh **kitchen ya delivery truck** hai jo in tiffin boxes ko sambhalta aur chalata hai. Agar truck hi band hoga, toh tiffin delivery kaise hogi? Isliye jab tak Docker Desktop on nahi hoga, koi tiffin start nahi ho sakta.

### Chaaron ka farq (Recipe se Tiffin tak):
1. **Dockerfile (Recipe Book):** Ek sada kagaz jismein step-by-step instructions likhe hain: *"1 cup Python dalo, requirements.txt ke masale bhuno, aur code ko mix karo."*
2. **Docker Image (Freezer mein rakha Frozen Food packet):** Recipe padhkar humne ek packet bana liya jo freeze ho chuka hai. Yeh abhi chal nahi raha, bas ek file bankar rakha hua hai.
3. **Docker Container (Asli garam tiffin jo khul chuka hai):** Jab tum us frozen packet ko microwave mein garam karke table par rakh dete ho aur khane lagte ho. Yaani jab tumhara software laptop par zinda hokar chalne lagta hai, tab use container kehte hain.
4. **Docker Compose (Shaadi ka Halwai / Event Manager):** Tumhare project mein 4 alag-alag cheezein hain (1 security guard, 1 API manager, 2 databases). Ab charon ko ek-ek karke hath se start karoge toh thak jaoge. `docker-compose.yml` ek single button hai jo sabhi 4 containers ko ek sath line mein khada karke on kar deta hai.

### Jab tum `docker compose up` chalate ho, toh background mein kya hota hai?
Jaise hi tum yeh command likhte ho, Docker turant 4 mini-computers (containers) start karta hai:
1. Ek container mein **Nginx (Security Guard)** baith jata hai.
2. Doosre mein **FastAPI (Manager)** baith jata hai.
3. Teesri mein **Vault Database (Tijori ka Record)** shuru hota hai.
4. Chauthe mein **Target Database (Dukan ka Live Database)** shuru hota hai.

Aur in charon ke beech ek private walkie-talkie connection chalu kar deta hai jiska naam hai **`vault_net`**, taaki yeh aapas mein secret baatein kar sakein aur bahar internet par koi inki aawaz na sun sake.

---

## 3. Step-by-Step Kaam Kaise Hota Hai (Full Flow)

Maan lo tum chair par baithe ho aur tumne terminal par button dabaya: *"Mujhe 'TARGET_DB_PASSWORD' wala secret save karna hai."*

```text
[User / Developer] 
       │ 1. Request bhejta hai (HTTPS)
       ▼
┌───────────────────────────────┐
│ Nginx (Gatekeeper Guard)      │ ──► Speed limit check & Fake cert roka
└──────────────┬────────────────┘
               │ 2. Clean request forward karta hai
               ▼
┌───────────────────────────────┐
│ FastAPI (Branch Manager)      │ ──► "Tumhara ID Card (JWT) dikhao!"
└──────────────┬────────────────┘
               │ 3. ID valid hai? Role (Admin/Dev) check hua
               ▼
┌───────────────────────────────┐
│ Crypto Machine (Jadugar)      │ ──► Plain password ko banaya "x8#F@9!k..." (AES-256-GCM)
└──────────────┬────────────────┘
               │ 4. Encrypted text & 12-byte Nonce
               ▼
┌───────────────────────────────┐
│ MySQL vault_db (Tijori Room)  │ ──► Ciphertext save hua (Version 1)
└──────────────┬────────────────┘
               │ 5. Register entry
               ▼
┌───────────────────────────────┐
│ Munshi Ji (Audit Log)         │ ──► "Admin ne secret banaya — Status: SUCCESS"
└───────────────────────────────┘
```

### Step 1: Main Gate par Nginx (The Gatekeeper Guard)
Tumhari request sabse pehle Nginx ke paas aati hai. 
* Guard pehle dekhta hai: *"Kya tum safe raste (HTTPS) se aaye ho?"* Haan!
* Fir dekhta hai: *"Kahin tum chor toh nahi jo ek second mein 100 baar darwaza todne ki koshish kar raha hai?"* (Rate Limiting). Agar sab theek hai, toh guard muskurakar darwaza kholta hai aur tumhe andar manager ke cabin mein bhejta hai.

### Step 2: Cabin mein FastAPI (The Branch Manager)
FastAPI chair par baitha manager hai. Yeh tumse bolta hai: *"Apna ID Card (JWT Token) dikhao!"*
* Tum use apna digital card dikhate ho.
* Manager card ko scan karta hai: *"Acha, tumhara naam Bishal hai aur tumhara role 'Admin' hai. Admin ko tijori mein naya saman rakhne ki poori permission hai. Aao, aage aao."*

### Step 3: Crypto Machine (Jadugar / Tala-Chabi)
Tumne manager ko apna password diya: `"MereBankKaPassword@123"`.
Lekin manager itna hoshiyar hai ki woh is password ko kagaz par direct nahi likhta. Woh use ek **Jadui Machine (AES-256-GCM)** ke andar daal deta hai.
* Machine ek 12-number ka naya random panna nikaalti hai (jise **Nonce** kehte hain).
* Aur ek master chaabi (**Master Key**) se ghuma kar tumhare password ko aisi bhasha bana deti hai: `8f*#dK9!2xLq...`.
* Ab agar duniya ka sabse bada hacker bhi database chura le, toh use sirf yeh kachra code dikhega, asli password kabhi nahi dikhega!

### Step 4: Vault Database (Tijori Room)
Yeh kachra code (encrypted password) aur woh 12-number ka panna database ki tijori mein `Version 1` bankar lock ho jata hai.

### Step 5: Audit Log (Munshi Ji ka Register)
Jaise hi kaam khatam hua, corner mein baithe Munshi Ji apni moti diary kholte hain aur bina koi shor machaye likh dete hain:
> *"Date: 28 Nov, Time: 03:00 AM | User: Bishal (Admin) | Kaam: Naya Secret Banaya | Kahaan se: IP 127.0.0.1 | Status: SUCCESS"*

Lekin Munshi ji itne wafadar hain ki diary mein kabhi bhi asli password nahi likhte, bas kaam ki entry karte hain!

---

## 4. Do Databases aur Automatic Password Change (Rotation)

### Is project mein DO MySQL Databases kyun hain?
Isko aise samjho:
* **Database 1 (`vault_db` - Tijori Ka Register):** Yeh tijori ka apna personal database hai. Ismein sirf Vault ka data rehta hai—users ke accounts, encrypted passwords ke tukde, aur Munshi ji ki diary (audit logs).
* **Database 2 (`target_db` - Company ki Dukan):** Yeh company ka asli live database hai jahan customer ka data pada hai. Is database ka ek user hai jiska naam hai `app_user`.

Hum yeh do database isliye lagate hain taaki hum real-life proof dikha sakein ki hamari Tijori doosre database mein ghus kar uska password live badal sakti hai!

### Automatic Password Change (Rotation) bina kisi insaan ke kaise hota hai?
Socho ek aisi ghadi jo har 60 second par tick-tick karti hai (**APScheduler**).

1. **Ghadi ka alarm baja:** Har 60 second mein background mein ek chhota sa program jagta hai aur Tijori se poochhta hai: *"Arre bhai, kya kisi password ke 30 din poore ho gaye?"*
2. **Naya Password Banna:** Jaise hi usne dekha ki 30 din poore ho gaye, program turant ek 32-letter ka super-strong password khud hi bana leta hai (jaise: `wP9#kL2$mQ...`).
3. **Dukan par jakar tala badalna:** Vault seedhe `target_db` ke paas jata hai aur bolta hai: *"Suno, `app_user` ka purana password hatao aur yeh naya wala laga do!"*
4. **Test karna (Most Important):** Vault turant naye password se login karke check karta hai ki kya naya tala sach mein khul raha hai?
   * **Agar chal gaya:** Toh Vault apne paas naya password encrypt karke `Version 2` bana leta hai, purane ko inactive kar deta hai, aur diary mein likhta hai: *"Password auto-rotate ho gaya!"*
   * **Agar fail ho gaya:** Toh Vault darta nahi hai! Turant rollback karta hai, purane password ko hi chalne deta hai taaki dukan ka kaam na ruke, aur diary mein laal pen se likhta hai: *"Rotation FAIL hua, chhed-chhad nahi ki gayi."*

---

## 5. Har Main File Ka Simple Kaam (Kaunsi File Kya Karti Hai?)

1. **`app/main.py` (Engine / Switchboard):** 
   Yahan se poora project start hota hai. Yeh database ki tables banata hai, pehli baar admin account banata hai, aur auto-rotation wali ghadi ko chalu karta hai.
2. **`app/crypto.py` (Jadugar / Tala-Chabi Specialist):** 
   Iska bas ek hi kaam hai—plain password ko kachra code (encrypt) banana aur zaroorat padne par kachra code ko wapas asli password (decrypt) banana.
3. **`app/auth.py` (Police Chowki / ID Card Checker):** 
   Yeh login check karta hai, JWT token (wristband) deta hai, aur check karta hai ki banda Admin hai ya Normal Developer.
4. **`app/rotator.py` (Automated Mechanic):** 
   Yeh woh mechanic hai jo target database mein jakar password badalta hai, test karta hai, aur version update karta hai.
5. **`app/models.py` (Tables ka Khaka / Design):** 
   Yeh batata hai ki database ke andar kaun-kaun se columns honge (jaise username, role, encrypted_value, timestamp).
6. **`app/schemas.py` (Chhalni / Form Checker):** 
   Yeh check karta hai ki user jo data bhej raha hai woh sahi format mein hai ya nahi (jaise password kam se kam 8 letters ka hona chahiye).
7. **`app/audit.py` (Munshi Ji):** 
   Jab bhi koi login kare ya password dekhe, yeh file chupke se diary mein entry note kar leti hai.
8. **`nginx/nginx.conf` (Guard ki Rulebook):** 
   Bahar ke security guard (Nginx) ko batata hai ki HTTPS certificate kahan hai, kitni speed se aane dena hai, aur choron ko kaise rokna hai.
9. **`scripts/generate_certs.sh` (Digital Stamp Maker):** 
   Computer par HTTPS ke liye digital certificate banata hai.
10. **`Dockerfile` (Tiffin banane ki Recipe):** 
   Docker ko batata hai ki Python install karo, hamara code dalo aur ek surakshit user bana kar container ready karo.
11. **`docker-compose.yml` (Master Remote Control):** 
   Ek single file jo chaaron dabbon (Nginx, API, Vault DB, Target DB) ko ek sath on aur off karti hai.
12. **`.env` (Khufiya Diary):** 
   Master key, passwords, aur database ki secret settings ko sambhal kar rakhti hai.

---

## 🎯 Summary Ek Line Mein:
> **"Tumne ek aisi digital tijori banayi hai jo computer ke andar tiffin box (Docker) mein band hokar chalti hai. Bahar ek gatekeeper (Nginx) khada hai, andar manager (FastAPI) baitha hai. Tum jo bhi password dete ho, jadugar (AES) use band kar deta hai, munshi (Audit) diary mein note kar leta hai, aur ek mechanic (Rotator) har mahine bina bole password badal deta hai. Bas yahi hai tumhara poora project!"**
