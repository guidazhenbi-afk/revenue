import argparse
from pathlib import Path
import os
from storage.runner import (
    input_table,
    output_table,
    create_template_csv,
    add_schema,
    refresh_out,
    restore_table
)

def main():
    parser = argparse.ArgumentParser(
        description="CLI for database operations\n\n例:\n  python cli.py ouput actual",
        formatter_class=argparse.RawTextHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # input
    p_input = sub.add_parser("input", help="CSV を読み込んでテーブル更新")
    p_input.add_argument("table", help="更新対象のテーブル名")

    # output
    p_output = sub.add_parser("output", help="テーブルを CSV に出力")
    p_output.add_argument("table", help="出力対象のテーブル名")
    p_output.add_argument("--out_rule", help="export の SQL ルール")

    # template
    p_template = sub.add_parser("template", help="インポート用テンプレートCSVを作成")
    p_template.add_argument("table", help="対象テーブル名")
    p_template.add_argument("--overwrite", action="store_true", help="既存ファイルを上書き")

    # add_schema
    p_add = sub.add_parser("add_schema", help="SCHEMA にテーブルを追加")
    p_add.add_argument("table", help="追加するテーブル名")
    p_add.add_argument("--pk", nargs="*", default=[], help="primary_key のリスト")
    p_add.add_argument("--in_columns", nargs="*", default=[], help="import 用カラム")
    p_add.add_argument("--out_columns", nargs="*", default=[], help="export 用カラム")
    p_add.add_argument("--out_rule", default="", help="export の SQL ルール")

    # refresh
    sub.add_parser("refresh", help="storage/out 内の全ファイルを削除（確認付き）")

    # restore
    p_restore = sub.add_parser("restore", help="バックアップからテーブルを復元")
    p_restore.add_argument("table", help="復元対象のテーブル名")

    args = parser.parse_args()

    if args.command == "input":
        csv_path = Path(f"storage/in/{args.table}.csv")
        if not csv_path.exists():
            raise FileNotFoundError(f"CSVが存在しません: {csv_path}")
        backup_path = input_table(args.table, csv_path)
        if backup_path:
            print(f"backup: {backup_path}")
            os.startfile(backup_path)
        else:
            print("backupなし")

    elif args.command == "output":
        out_path = output_table(args.table, args.out_rule)
        print(f"output: {out_path}")
        os.startfile(out_path)

    elif args.command == "template":
        template_path = create_template_csv(args.table, overwrite=args.overwrite)
        os.startfile(template_path)
        
    elif args.command == "add_schema":
        add_schema(
            table_name=args.table,
            pk=args.pk,
            in_columns=args.in_columns,
            out_columns=args.out_columns,
            out_rule=args.out_rule
        )
        print(f"schemaに {args.table} を追加しました。")

    elif args.command == "refresh":
        files = refresh_out(dry_run=True)
        if not files:
            print("storage/out に削除対象のファイルはありません。")
            return
        print("削除対象のファイル一覧:")
        for f in files:
            print(f"  {f.name}")
        confirm = input("本当に全ファイルを削除しますか？ [y/n]: ").strip().lower()
        if confirm != "y":
            print("削除をキャンセルしました。")
            return
        deleted_files = refresh_out(dry_run=False)
        print(f"{len(deleted_files)} ファイルを削除しました。")

    elif args.command == "restore":
        restore_table(args.table)

if __name__ == "__main__":
    main()
