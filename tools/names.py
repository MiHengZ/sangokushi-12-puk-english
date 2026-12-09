"""Build the English officer-name table (work/names.json + review rows).
Sources: Scenario0 section 31 (master roster, 144-byte records: family +8, given +13, courtesy +18, reading +23)
and the 584-byte officer table (given +4, family +9, reading +14, courtesy +39) found in every PK scenario."""
import json, re
from pypinyin import lazy_pinyin

GAIJI = {'':'瓚','':'郃','':'蒯','':'傕','':'詡','':'龐','':'繇','':'邈',
 '':'騭','':'闞','':'玠','':'邢','':'歆','':'闓','':'譙','':'琬','':'郝',
 '':'褚','':'璝','':'綝','':'笮','':'祜','':'蕤','':'毌','':'瓘','':'琰',
 '':'龔','':'眭','':'宓','':'禕','':'蹋','':'氐','':'臏','':'淩','':'嬴',
 '':'璜','':'罃','':'□'}
PY = {'瓚':'zan','郃':'he','蒯':'kuai','傕':'jue','詡':'xu','龐':'pang','繇':'yao','邈':'miao','騭':'zhi','闞':'kan','玠':'jie',
 '邢':'xing','歆':'xin','闓':'kai','譙':'qiao','琬':'wan','郝':'hao','褚':'chu','璝':'gui','綝':'chen','笮':'ze','祜':'hu','蕤':'rui',
 '瓘':'guan','琰':'yan','龔':'gong','眭':'sui','宓':'mi','禕':'yi','蹋':'ta','氐':'di','臏':'bin','淩':'ling','嬴':'ying','璜':'huang',
 '罃':'ying','長':'chang','都':'du','栄':'rong','繁':'fan','員':'yuan','沮':'ju','覧':'lan','覽':'lan','乂':'yi','儁':'jun',
 '勳':'xun','彧':'yu','曄':'ye','鬘':'man','朶':'duo','兀':'wu','柯':'ke','喃':'nan','荼':'tu','鄂':'e','焦':'jiao','触':'chu','豊':'feng','鉄':'tie','戯':'xi'}
SUR = {'単':'shan','楽':'yue','区':'ou','曾':'zeng','仇':'qiu','解':'xie','蓋':'gai','覃':'tan','査':'zha','召':'shao','種':'chong',
 '毌丘':'guanqiu','尉遅':'yuchi','万':'wan','華':'hua','費':'fei','賈':'jia','句':'gou','祭':'zhai','繁':'po','沮':'ju','曹':'cao','臧':'zang'}

def real(s): return ''.join(GAIJI.get(c, c) for c in s)
def py(s):
    s = real(s); out = []
    for ch in s:
        out.append(PY.get(ch) or lazy_pinyin(ch)[0])
    return ''.join(out).replace('v', 'u').replace('ü', 'u')
def fam_py(s):
    r = real(s)
    if r in SUR: return SUR[r].capitalize()
    if r[:1] in SUR and len(r) == 1: return SUR[r].capitalize()
    return py(s).capitalize()
def cap(s): return py(s).capitalize() if s else ''

# Whole-person overrides: key = family+given as stored (gaiji already real), value = (family, given, note)
OVR = {
 # women recorded as 「X氏」, named the way Koei names them, or Lady X
 '郭氏':('Guo','Nuwang','Cao Pi\'s empress; Koei name (user)'),
 '甄氏':('Zhen','Ji','Koei name'),
 '張氏':('Empress','Zhang','Zhang Fei\'s daughter, Liu Shan\'s empress (DW: Xingcai)'),
 '夏侯氏':('Xiahou','Ji','Zhang Fei\'s wife; Koei/DW name'),
 '甘氏':('Lady','Gan','Liu Bei\'s wife'), '糜氏':('Lady','Mi','Liu Bei\'s wife'), '卞氏':('Lady','Bian','Cao Cao\'s wife'),
 '蔡氏':('Lady','Cai','Liu Biao\'s wife'), '鄒氏':('Lady','Zou','Zhang Ji\'s wife'), '樊氏':('Lady','Fan','Zhao Fan\'s sister-in-law'),
 '劉氏':('Lady','Liu','Yuan Shao\'s wife'), '何氏':('Empress','He','Emperor Ling\'s empress (check)'),
 '孫氏':('Lady','Sun','Sun Ce\'s daughter, Lu Xun\'s wife; "Lady Sun" also used for Sun Shangxiang'),
 '徐氏':('Lady','Xu','Sun Yi\'s wife'),
 '呉国太':('Lady','Wu','Sun Jian\'s wife (Wu Guotai)'),
 '霊帝':('Emperor','Ling',''), '献帝':('Emperor','Xian',''),
 # one-word non-Han names (Koei style)
 '阿会喃':('Ahuinan','',''), '兀突骨':('Wutugu','',''), '木鹿大王':('King','Mulu',''), '朶思大王':('King','Duosi',''),
 '董荼那':('Dongtuna','',''), '金環三結':('Jinhuan','Sanjie',''), '忙牙長':('Mangyachang','',''), '沙摩柯':('Shamoke','',''),
 '帯来洞主':('Dailai','Dongzhu',''), '胡車児':('Hu','Ju\'er','Koei: Hu Ju\'er'), '蹋頓':('Tadun','',''), '丘力居':('Qiuliju','',''),
 '歩度根':('Budugen','',''), '俄何焼戈':('Ehe','Shaoge',''), '軻比能':('Kebineng','',''), '花鬘':('Hua','Man',''),
 '厳白虎父':("Yan Baihu's",'Father','family placeholder (probably never shown)'), '呉国の父':("Wu Guotai's",'Father','family placeholder (probably never shown)'),
 '雅丹':('Yadan','','Qiang leader'), '傅士仁':('Fu','Shiren','Koei: Fu Shiren'), '天地志狼':('Amachi','Shiro','Ryuroden protagonist (Japanese)'),
 '嬴政':('Ying','Zheng','First Emperor of Qin'), '項籍':('Xiang','Ji','Xiang Yu'),
 '□覽':('□','Lan','unidentified first character (reading キラン) - please check'),
}
SENGOKU = {'明智光秀':('Akechi','Mitsuhide'),'浅井長政':('Azai','Nagamasa'),'上杉景勝':('Uesugi','Kagekatsu'),'大谷吉継':('Otani','Yoshitsugu'),
 '大友宗麟':('Otomo','Sorin'),'柿崎景家':('Kakizaki','Kageie'),'片倉景綱':('Katakura','Kagetsuna'),'片倉重長':('Katakura','Shigenaga'),
 '加藤清正':('Kato','Kiyomasa'),'上泉信綱':('Kamiizumi','Nobutsuna'),'蒲生氏郷':('Gamo','Ujisato'),'斎藤道三':('Saito','Dosan'),
 '真田信幸':('Sanada','Nobuyuki'),'真田幸村':('Sanada','Yukimura'),'柴田勝家':('Shibata','Katsuie'),'島津家久':('Shimazu','Iehisa'),
 '島津忠恒':('Shimazu','Tadatsune'),'島津義弘':('Shimazu','Yoshihiro'),'鈴木重秀':('Suzuki','Shigehide'),'武田信繁':('Takeda','Nobushige'),
 '立花道雪':('Tachibana','Dosetsu'),'立花宗茂':('Tachibana','Muneshige'),'津軽為信':('Tsugaru','Tamenobu'),'南部晴政':('Nanbu','Harumasa'),
 '北条氏康':('Hojo','Ujiyasu'),'本庄繁長':('Honjo','Shigenaga'),'本多忠勝':('Honda','Tadakatsu'),'宮本武蔵':('Miyamoto','Musashi'),
 '毛利元就':('Mori','Motonari'),'最上義光':('Mogami','Yoshiaki'),'山県昌景':('Yamagata','Masakage'),'山本勘助':('Yamamoto','Kansuke'),
 '泉真澄':('Izumi','Masumi'),'織田信長':('Oda','Nobunaga'),'前田利家':('Maeda','Toshiie'),'羽柴秀吉':('Hashiba','Hideyoshi'),'徳川家康':('Tokugawa','Ieyasu'),
 '伊達政宗':('Date','Masamune'),'佐竹義重':('Satake','Yoshishige'),'武田信玄':('Takeda','Shingen'),'真田昌幸':('Sanada','Masayuki'),
 '上杉謙信':('Uesugi','Kenshin'),'直江兼続':('Naoe','Kanetsugu'),'今川義元':('Imagawa','Yoshimoto'),'松永久秀':('Matsunaga','Hisahide'),
 '黒田孝高':('Kuroda','Yoshitaka'),'島津義久':('Shimazu','Yoshihisa'),'井伊直政':('Ii','Naomasa'),'福島正則':('Fukushima','Masanori'),
 '竹中重治':('Takenaka','Shigeharu'),'石田三成':('Ishida','Mitsunari'),'島左近':('Shima','Sakon'),'鍋島直茂':('Nabeshima','Naoshige'),
 '武田勝頼':('Takeda','Katsuyori'),'伊達成実':('Date','Shigezane'),'真田幸隆':('Sanada','Yukitaka'),'丹羽長秀':('Niwa','Nagahide'),
 '滝川一益':('Takigawa','Kazumasu'),'高坂昌信':('Kosaka','Masanobu'),'柳生宗厳':('Yagyu','Muneyoshi'),'島津貴久':('Shimazu','Takahisa'),
 '斎藤朝信':('Saito','Tomonobu'),'前田慶次':('Maeda','Keiji'),'島津歳久':('Shimazu','Toshihisa'),'秋山信友':('Akiyama','Nobutomo'),
 '片倉喜多':('Katakura','Kita')}
GENERIC = {'大盾兵長':('Shield','Captain'),'騎兵長':('Cavalry','Captain'),'重弓兵長':('Heavy Archer','Captain'),'重騎兵長':('Heavy Cavalry','Captain'),
 '弓兵長':('Archer','Captain'),'敵槍兵長':('Enemy Spearmen','Captain'),'山賊頭領':('Bandit','Chief'),'烏丸単于':('Wuhuan','Chanyu'),
 '匈奴単于':('Xiongnu','Chanyu'),'山越大王':('Shanyue','Great King'),'氐羌大王':('Di-Qiang','Great King'),'南蛮大王':('Nanman','Great King'),
 '策士':('Strategist',''),'伝令':('Messenger',''),'武官':('Military','Officer'),'老婆':('Old','Woman'),'文官':('Civil','Official'),'童子':('Young','Boy'),'兵士':('Soldier',''),'民':('Commoner',''),'老翁':('Old','Man'),
 '宦官':('Eunuch',''),'槍兵長':('Spearmen','Captain'),'敵騎兵長':('Enemy Cavalry','Captain'),'敵弓兵長':('Enemy Archer','Captain'),
 '重槍兵長':('Heavy Spearmen','Captain'),'戦車兵長':('Chariot','Captain'),'連弩兵長':('Crossbow','Captain'),'山賊将':('Bandit','Leader'),
 '南蛮将':('Nanman','Leader'),'烏丸将':('Wuhuan','Leader'),'匈奴将':('Xiongnu','Leader'),'山越将':('Shanyue','Leader'),'氐羌将':('Di-Qiang','Leader')}

def english(F, G):
    """-> (family, given, note, group)"""
    f, g = real(F), real(G)
    k = f + g
    if k in OVR: a, b, n = OVR[k]; return a, b, n, 'special'
    if k in SENGOKU: return SENGOKU[k] + ('', 'sengoku')
    if k in GENERIC: return GENERIC[k] + ('', 'generic')
    if g in ('の父',) or (g.endswith('父') and len(g) == 2):
        who = f + (g[0] if g != 'の父' else '')
        if g != 'の父':     # 夏侯 + 惇父 style
            fe, ge = fam_py(F), cap(g[0])
        else:
            n = len(who)
            fl = 2 if who[:2] in ('夏侯', '公孫') else 1
            fe, ge = fam_py(who[:fl]), cap(who[fl:])
        return f"{fe} {ge}'s".strip(), 'Father', 'family placeholder (probably never shown)', 'placeholder'
    return fam_py(F) if F else '', cap(G), '', 'officer'
