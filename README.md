# PawVerse צ���� �� PetVerse

**�����߹�һ����** ��ɫ�����Ͱ�Ϊ���ĳ����������������ƽ̨��V0.1 ����������

## ��ǰ����״̬
Դ�롢���ݿ�Ǩ�ơ�ǰ�˹�����ԭ��Ԥ��è����Windows �������Ѿ���������ͨ������ҵ��/ý����ԡ�ǰ��������ԡ����ͼ�顢������Ǩ��������顣**��ǰִ�л������� Python ���� socketpair��HTTP ��ʵ������������Դ���ɣ���Ӧ��Ϊȫ������ͨ����** GitHub Actions �ṩ Windows ���������������ͼ���

## Windows ����
1. ��װ Python 3.12 �� Node.js 22.12+�����п���������
2. ���زֿ� ZIP ��������ѹ��
3. ˫�� `start.bat`���״ΰ�װ������Ҫ���磬ʧ�ܻᱣ�����󴰿ڡ�
4. ���� `http://127.0.0.1:8766`��ע���Լ����˺š���Ĭ���˺š���Ԥ��ҵ�����ݡ�
5. �������� �� �ϴ���Ƭ �� ģ�͹����н���Ԥ��ģ�� �� �����԰ �� ���������������� �� �鿴��Ʒ����䡣

�����������ڴ򿪣��رմ���ֹͣ�������ݱ����� `storage/`���ٴ���������������������ɱ��������Ŀ���̣���ʹ�� Docker �򱾵� AI ��ģ�͡�

## ��ʵ����߽�
- ע�ᡢ��¼���˳���HttpOnly �Ự���û����ݸ��롣
- Ψһ Pet ID�����������༭������ɾ����
- ��ʵ��Ƭ�ϴ�������У�顢�˹���ۼ�¼���� AI ʶ����ȷδ���롣
- ���ݿ�־û�Ԥ��ģ���첽���������ָ���GLB ���롢��汾������
- Three.js/GLTFLoader/AnimationMixer����ͷ���ơ����ֻ������廥����������ͼ��Ʒ��
- ��ɫ�������봩����ʷ����Ʒ�ϴ�/����/ɾ�����ɳ��¼�����䡣
- ������Ϣչʾ��ģ�����֪ͨ��������ơ�

ԭ��Ԥ��è���Ƿ�񻯻����ʲ������Ǹ�дʵ��Ƭ�ؽ����ⲿ GLB �Ĺ�������װ��λ��������䡣�� 3D��S3��PostgreSQL ����������δ��ɣ��������������󡣲��������¡��̳ǡ�����ݿ�ҳ�档

## ����Ŀ¼
| Ŀ¼ | ְ�� |
|---|---|
| frontend/src/api��stores��router | ���󡢻Ự״̬��·������ |
| frontend/src/pages��styles | ��ʵҵ��ҳ�����ɫ���ϵͳ |
| frontend/src/three | GLB ���ء���԰��Ⱦ����������Դ�ͷ� |
| backend/app/api | identity/pets/media/models/companionship ����ģ�� |
| backend/app/core.py��security.py | ���ݿ����á�������Ự |
| backend/app/models.py��schemas.py��services.py | ʵ�塢����Լ�����ļ�/������� |
| backend/migrations | �ɻع�Ǩ���붳�� schema |
| assets/pets | ԭ��è�� GLB���ں����� |
| tests��frontend/tests | ҵ��Ȩ�ޡ�ý�塢HTTP����ʵ��������� |
| scripts | ���������ݡ�Ǩ�Ƽ�顢ģ������ |
| docs | �ܹ���ER��API�����ϵͳ�����Ա��桢��һ�׶� |

## ���������
��ˣ�`python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8766`���Ȱ�װ������Ǩ�ƣ���

ǰ�ˣ�`cd frontend` �� `npm ci`��`npm run dev`��API ������ 8766��

������飺`python -m pytest tests -q`��`python scripts/check_migration.py`���� frontend �� `npm test`��`npm run build`��

���������װ `playwright==1.64.1`��`python -m playwright install chromium`����������������ݿ�ķ����ִ�� `python tests/browser_e2e.py`�����ᴴ�������˺����������ʵ�������ݿ����С���ͼ��� `docs/screenshots/`��

���� API��`/docs`�����ݣ�ֹͣ����� `python scripts/backup.py`��

����� [�ܹ�](docs/architecture.md)��[���ݿ� ER](docs/database.md)��[API](docs/api.md)��[���ϵͳ](docs/design-system.md)��[���Ա���](docs/test-report.md)��[��һ�׶�](docs/next-iteration.md)��

