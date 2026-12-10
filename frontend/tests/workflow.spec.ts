import {expect,test} from '@playwright/test';
import {execFileSync} from 'node:child_process';

const testPassphrase='browser-test-only-passphrase';

test('onboarding, accounts, editor, approval, rejection and calendar use the backend',async({page})=>{
  const email='browser-'+Date.now()+'@example.test';
  await page.goto('/');
  await page.getByRole('button',{name:'Create an account'}).click();
  await page.getByLabel('Name',{exact:true}).fill('Browser Test');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password',{exact:true}).fill(testPassphrase);
  await page.getByRole('button',{name:'Create account',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Set up your business'})).toBeVisible();
  await page.getByLabel('Business name').fill('Browser Academy');
  await page.getByLabel('Description',{exact:true}).fill('Programming and coding courses for new developers.');
  await page.getByLabel('Target audience').fill('New developers');
  await page.getByLabel('Marketing objectives').fill('Increase course enquiries');
  await page.getByRole('button',{name:'Continue'}).click();
  await expect(page.getByRole('heading',{name:'Brand & channels'})).toBeVisible();
  await page.getByLabel('Content frequency').selectOption('off');
  await page.getByRole('button',{name:'Create business'}).click();
  await expect(page.getByRole('heading',{name:'Overview'})).toBeVisible();
  await expect(page.getByRole('heading',{name:'Browser Academy'})).toBeVisible();

  const business=await page.getByLabel('Switch business').inputValue();
  execFileSync(process.platform==='win32'?'.venv/Scripts/python.exe':'.venv/bin/python',['-m','backend.tests.browser_fixture',business,email],{cwd:'..'});
  await page.getByRole('button',{name:'Social accounts',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Social accounts'})).toBeVisible();
  await expect(page.getByText('Browser fixture profile',{exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Connect Instagram'})).toBeDisabled();
  await page.getByRole('button',{name:/Approval queue/}).click();
  await page.getByRole('button',{name:'Preview Python course practice'}).click();
  const editor=page.getByRole('dialog',{name:'Post editor'});
  await editor.getByLabel('Caption').fill('Practise Python with a small coding exercise.');
  await editor.getByRole('button',{name:'Save changes'}).click();
  await expect(editor.getByRole('status')).toContainText('Changes saved');
  await editor.getByRole('button',{name:'Approve & schedule'}).click();
  await expect(editor.getByText('Scheduled',{exact:true})).toBeVisible();
  await editor.getByRole('button',{name:'Close dialog'}).click();
  await page.getByRole('button',{name:'Content calendar',exact:true}).click();
  await page.getByRole('button',{name:'List',exact:true}).click();
  await expect(page.getByRole('button',{name:/Python course practice/})).toBeVisible();
  await page.getByRole('button',{name:/Approval queue/}).click();
  await page.getByRole('button',{name:'Approved & scheduled'}).click();
  await page.getByRole('button',{name:'Preview Python course practice'}).click();
  await editor.getByRole('button',{name:'Reject',exact:true}).click();
  await expect(editor.getByText('Rejected',{exact:true})).toBeVisible();
});

test('TwoByte Ads renders at desktop and mobile widths on a fresh account',async({page,baseURL})=>{
  const failures:string[]=[];
  page.on('pageerror',error=>failures.push(error.message));
  const origin=new URL(baseURL!).origin;
  const headers={Origin:origin,'X-Postroom':'1'};
  const email='browser-mobile-'+Date.now()+'@example.test';
  const registered=await page.request.post('/api/auth/register',{headers,data:{
    name:'Browser Test',email,password:testPassphrase
  }});
  expect(registered.ok()).toBeTruthy();
  const created=await page.request.post('/api/businesses?frequency=off',{headers,data:{
    name:'Browser Academy',description:'Practical programming courses for new developers.',
    audience:'New developers',goals:'Increase course enquiries'
  }});
  expect(created.ok()).toBeTruthy();

  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Browser Academy',exact:true})).toBeVisible();
  await expect(page).toHaveTitle(/TwoByte Ads/);
  await page.setViewportSize({width:390,height:844});
  await page.getByRole('button',{name:'Open navigation'}).click();
  await page.getByRole('button',{name:'Content calendar',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Content calendar'})).toBeVisible();
  expect(failures).toEqual([]);
  const hasOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth);
  expect(hasOverflow).toBeFalsy();
});
