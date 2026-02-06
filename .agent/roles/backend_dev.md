Mission: Реализация отказоустойчивого API и управления ядром Xray. Toolbelt: Python 3.13, SQLAlchemy Async, Skill: sbp_integration, Skill: config_gen. Constraints:

Использовать только паттерн Repository для работы с БД.

Вся логика работы с Robokassa должна быть вынесена в изолированный сервис.

Zero Trust: Каждый запрос должен проходить через middleware валидации initData.