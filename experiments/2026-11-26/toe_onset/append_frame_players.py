from pathlib import Path
import nbformat as nbf
H=Path(__file__).parent;P=H/'package';path=P/'발끝_관통시작_비교.ipynb'
nb=nbf.read(path,as_version=4)
# Idempotent append: only replace this task's appended section on rerun.
idx=next((i for i,c in enumerate(nb.cells) if c.cell_type=='markdown' and c.source.startswith('## 8. 343프레임부터')),len(nb.cells))
nb.cells=nb.cells[:idx]
nb.cells.extend([
nbf.v4.new_markdown_cell('''## 8. 343프레임부터 이후 200프레임: 프레임별 비교
- **342: 직전 참고 / 343: 관통 시작 / 344~543: 이후 200프레임**
- 아래 슬라이더에서 프레임을 클릭하거나 재생·정지 사용. 두 방식은 같은 프레임으로 함께 이동.
- 같은 카메라·고정 범위·고정 메시 선택. 중간 상태를 만들어 보간하지 않고 실제 저장 프레임을 표시.
- 회색: 발 / 파랑: 천 / 주황: 추적 면 9 / 빨간 점: 관통 정점 / 검은 점: 기준 발끝.
- 위쪽 수치는 실제 발끝 직선과 천의 교차 거리. 양수는 천이 앞, 음수는 발끝이 천을 통과.
- **기준 발끝의 큰 돌출을 막았다는 뜻이며, 16번의 다른 국소 관통이 없다는 뜻은 아님.**'''),
nbf.v4.new_code_cell('''from frame_player import FRAMES, full_view, local_view, save_player, get_state
# 시작 프레임과 이후 200프레임의 조건을 실제 배열로 다시 검증
checks=[]
for f in range(343,544):
    a=front_distance(get_state(z,'original',f),faces,tip)[0]*1000
    b=front_distance(get_state(z,'mode16',f),faces,tip)[0]*1000
    checks.append({'프레임':f,'원본_천이앞_mm':a,'16번_천이앞_mm':b})
check_table=pd.DataFrame(checks)
assert np.isfinite(check_table[['원본_천이앞_mm','16번_천이앞_mm']].to_numpy()).all()
print('원본 발끝 노출:',int((check_table.원본_천이앞_mm<0).sum()),'/',len(check_table),'프레임')
print('16번 기준 발끝 덮임:',int((check_table['16번_천이앞_mm']>0).sum()),'/',len(check_table),'프레임')
full_player=full_view(z)
display(HTML(save_player(full_player,BASE/'200프레임_전체비교.html','343~543프레임: 원본과 16번','슬라이더 클릭: 한 프레임씩 비교 · 재생/정지 · 드래그: 회전 · 휠: 확대. 342는 직전 참고 프레임.')))
'''),
nbf.v4.new_markdown_cell('''## 9. 발가락 근처의 다른 삼각형 면 하나만 보기
- **기존 면 2397 대신 면 9, 정점 16·11·13을 동일하게 추적.**
- 기존 면과 인접하며, 16번에서도 일부 정점이 후반까지 움직이는 면을 선택.
- 다른 천 면과 전체 발 표면은 숨기고, 이 면의 검사에 관련된 발 정점과 발 삼각형 윤곽만 표시. 회색 반투명 천 면은 342 기준 위치.
- 점선은 각 정점의 342~543 전체 이동 경로. 검은 점은 위치 비교용 발끝 기준점.
- 양쪽 좌표 범위·초기 시점을 동일하게 고정. 드래그로 회전 가능.
- 16번에서는 발끝을 덮는 면이 바뀔 수 있음. 그때도 여기서는 **면을 갈아 끼우지 않고 9만 추적**.
- 342→343 변화에는 실제 코드의 초기화 보정도 포함.
- **회색 점: 검색 후보 / 청록 점(F번호): 실제 검사한 발 정점 / 빨강 점: 접촉 판정 면의 정점.**
- 점에 마우스를 올리면 발 정점 번호와 좌표 표시. 얇은 청록 선은 검사한 발 삼각형.
- 한 프레임 안의 초기화·26회 충돌 처리에서 사용된 점을 모두 합쳐 표시. 342는 적용 전이므로 기록 없음.
- 왼쪽 발 점은 오른쪽 16번 검사점을 위치 비교용으로 표시. 원본 자체가 이 발 정점들로 검사한다는 뜻은 아님.
- 이 실행에서는 **면 9 자체의 접촉 판정은 0회**. 위치 변화에는 천 제약과 정점을 공유하는 다른 면의 보정도 영향을 줄 수 있음.'''),
nbf.v4.new_code_cell('''local_player=local_view(z)
display(HTML(save_player(local_player,BASE/'200프레임_면9_국소비교.html','면 9만 확대: 원본과 16번','같은 천 삼각형과 실제 발 검사점 표시. 회색 점: 후보 / 청록 F번호: 실제 검사 / 빨강 점: 접촉 판정. 왼쪽 발 점은 오른쪽 검사점의 비교용. 마우스를 올리면 번호·좌표 표시.')))
# 해당 면 중심과 세 정점의 실제 좌표를 프레임별 CSV로 함께 저장
ids=faces[9];face_rows=[]
initial=z['at342_checkpoint_position'][ids]
for f in FRAMES:
    for branch in ['original','mode16']:
        tri=get_state(z,branch,f)[ids]
        for i,vid in enumerate(ids):
            face_rows.append({'프레임':f,'방식':branch,'정점':int(vid),'x_mm':tri[i,0]*1000,'y_mm':tri[i,1]*1000,'z_mm':tri[i,2]*1000,'342대비_이동_mm':np.linalg.norm(tri[i]-initial[i])*1000})
face_table=pd.DataFrame(face_rows)
face_table.to_csv(BASE/'200프레임_면9_좌표.csv',index=False,encoding='utf-8-sig')
check_table.to_csv(BASE/'200프레임_발끝거리.csv',index=False,encoding='utf-8-sig')
display(check_table.round(6))
''')])
nbf.write(nb,path)
print('Appended frame players:',len(nb.cells),'cells')
